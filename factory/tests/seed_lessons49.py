"""Wave 49 (19.10.2026): the second half of lesson 6 («Как сделать для своего продукта», Kling 3.0) was missed by the first capture and
captured in the evening together with KLING_PROMPT_GUIDELINE.md. New techniques L6.13–L6.20 enter the registry as `missing`."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
SRC = '../AI generation/ai-kreativ-challenge/urok-6/lesson.md:{}'
GUIDE = '../AI generation/ai-kreativ-challenge/urok-6/KLING_PROMPT_GUIDELINE.md:27'
ROWS = [
    ('L6.13', SRC.format(41), 'Kling 3.0 как модель урока: I2V из первого кадра, дешевле Seedance, сильные эмоции'),
    ('L6.14', SRC.format(56), 'Длительность: до 15 с, оптимум 10–12 с; тайминг промпта = длина ролика; длительность считается из числа слов реплик (≈2,4 слова/с)'),
    ('L6.15', SRC.format(57), 'Языки речи и липсинка Kling: китайский, английский, японский, корейский, испанский; русский — нет, генерим на английском'),
    ('L6.16', SRC.format(60), 'Мультисцены: Custom (на каждую сцену свой промпт, длительность и элементы) и Auto (один промпт с тегами Scene1/Scene2 и таймингами); до 15 с всего'),
    ('L6.17', SRC.format(79), 'Эмоция управляется эмоциональным окрасом в промпте и знаками препинания реплик («,», «.», «!», «?»)'),
    ('L6.18', SRC.format(93), 'Элементы: референсы персонажа — картинки (несколько ракурсов) или видео 3–8 с — для консистентности'),
    ('L6.19', GUIDE, 'Промпт по гайду Kling: якорь первого кадра без пересказа, одно действие с конечным состоянием, реплики [Метка: тон]: "дословно", одно движение камеры, строка эмбиента, закрывающие ограничения, базовый негатив, самопроверка'),
    ('L6.20', SRC.format(96), 'Что должно получиться: 4 шота эмоции → раскрытие продукта → послание → развязка, нативный звук, промпт Shot 1–4'),
]


T = 'factory.tests.test_brief49_kling.Brief49Kling.'


def ev(test, function, assertion, observes, requirement):
    return dict(test=T + test, function=function, assertion=assertion, observes=observes, requirement=requirement)


DONE = {
    'L6.13': (['vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --model kling3_0 --duration 11 --context H007 --message H010 --resolution "Take the free check"'],
              ['emotion_hook.video_spec'], [ev('test_kling_card_plans_an_i2v_request_from_the_inspected_frame', 'emotion_hook.video_spec',
              "self.assertEqual((spec['model'], list(spec['media'])), ('kling3_0', ['start_image']))", "(spec['model'], list(spec['media']))", 'Kling 3.0 I2V из проверенного первого кадра')], 'Маршрут Kling 3.0 I2V из проверенного первого кадра работает; «дешевле Seedance» — утверждение урока, сравнительной котировки нет (котировка — по согласию Max).'),
    'L6.14': ([], ['kling_route.duration_for'], [ev('test_duration_follows_the_words_and_equals_the_clip', 'kling_route.duration_for',
              "self.assertEqual([K.duration_for(n) for n in (7, 8, 12, 24, 36, 37)], [3, 4, 5, 10, 15, None])", "[K.duration_for(n) for n in (7, 8, 12, 24, 36, 37)]",
              'длительность из числа слов по таблице гайда; карточка не длиннее/не короче нужного')], None),
    'L6.15': ([], ['kling_route.card_language'], [ev('test_only_the_lip_sync_languages_of_kling', 'kling_route.card_language',
              "self.assertEqual(K.card_language(self.talk()), 'en')", "K.card_language(self.talk())",
              'речь — строки английского банка (язык липсинка Kling), любой другой текст — отказ; русский не поддерживается')], None),
    'L6.16': ([], ['kling_route.request'], [ev('test_auto_and_custom_multi_scene', 'kling_route.request',
              "self.assertEqual((creq['params']['multi_shots'], creq['params']['sound']), (True, 'on'))", "(creq['params']['multi_shots'], creq['params']['sound'])",
              'Custom — multi_prompt по шотам (Omni), Auto — теги Scene с таймингами в одном промпте')], 'Auto (теги Scene, kling3_0) планируется, Custom (multi_prompt на Omni) — только предпросмотр, пока не снят контракт Omni для prompt + multi_prompt; по сцене на реплику, длительность каждой — по её словам, сумма = ролик; сцены строит компилятор из карточки (свой текст сцен нельзя — правило банка), элементы в Omni общие на клип — у схемы нет референсов по шотам.'),
    'L6.17': ([], ['kling_route.request'], [ev('test_tone_and_punctuation_steer_the_emotion', 'kling_route.request',
              "self.assertIn(f'[Hero: {K.TONE[\"crying\"]}]: \"{message}\"', req['prompt'])", "req['prompt']", 'тон эмоции в метке реплики, пунктуация строки банка сохранена')], None),
    'L6.18': ([], ['emotion_hook.video_spec', 'kling_route.check_elements'], [
              ev('test_photo_elements_ride_on_omni_and_video_elements_are_refused_with_the_reason', 'emotion_hook.video_spec',
                 "self.assertEqual(len(spec['media']['image_references']), 3)", "len(spec['media']['image_references'])", 'фото-элементы героя идут в image_references Kling Omni'),
              ev('test_photo_elements_ride_on_omni_and_video_elements_are_refused_with_the_reason', 'kling_route.check_elements',
                 "K.check_elements([self.root / f'x{i}.png' for i in range(5)])", "K.check_elements([self.root / f'x{i}.png' for i in range(5)])", 'не больше 4 фото-ракурсов')],
              'Фото-элементы (1–4 ракурса героя) планируются на Kling 3.0 Omni (одна сцена) через шлюз референсов (собственное происхождение + решение человека); видео-элемент 3–8 с проверяется по длительности, но Kling в Higgsfield не принимает видео-референсы (схема 19.10.2026) — отказ с причиной; видео-референсы есть у Seedance 2.0.'),
    'L6.19': ([], ['kling_route.request', 'kling_route.self_check'], [
              ev('test_prompt_follows_the_guide_and_its_self_check', 'kling_route.request', "self.assertEqual(req['problems'], [])", "req['problems']", 'промпт по гайду проходит самопроверку'),
              ev('test_prompt_follows_the_guide_and_its_self_check', 'kling_route.self_check',
                 "self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'] + ' Slow push-in, then orbit left.'))", "K.self_check(card, 'kling3_0', 'single', req['prompt'] + ' Slow push-in, then orbit left.')",
                 'два движения камеры ловятся самопроверкой')], 'Гайд закреплён SHA, компилятор применяет его детерминированно и проверяет самопроверкой; шаг урока «идея → LLM с гайдом → промпт» заменён компилятором намеренно (рекламный текст не пишет модель) — адаптация, а не исполнение шага.'),
    'L6.20': ([], ['kling_route.request'], [ev('test_auto_and_custom_multi_scene', 'kling_route.request',
              "self.assertEqual(len(shots), 4)", "len(shots)", '4 шота: эмоция → контекст → послание → развязка, нативный звук')], 'Структура эмоция → контекст → послание → развязка в 4 шота с нативным звуком работает; «раскрытие продукта» урока (шкатулка с подарком) не переносится: у PersProtect нет физического продукта, а карточка урока 6 запрещает экран продукта.'),
}


def mark(data):
    by = {r['id']: r for r in data['items']}
    for iid, (commands, functions, evidence, partial) in DONE.items():
        r = by[iid]
        r.update(status='partial' if partial else 'implemented', evidence=evidence, default_in_mass=False,
                 implementation=dict(commands=commands or ['vif.py emotion-hook video --file card.json --image frame.png --qc qc.json'],
                                     presets=['presets/video/kling-facts-2026-10-19.json', 'presets/video/kling_prompt_guideline.md'],
                                     tests=sorted({e['test'] for e in evidence}), functions=functions))
        if partial:
            r['decision'] = partial
        else:
            r.pop('decision', None)


X = 'factory.tests.test_brief49_examples.Brief49Examples.'


def examples(data):
    by = {r['id']: r for r in data['items']}
    rows = {
        'L5.25': (X + 'test_lesson5_examples_are_registered_and_every_one_maps_to_a_catalogue_surface', 'surfaces.validate_catalogue',
                  "self.assertEqual(S.validate_catalogue(), [])", "S.validate_catalogue()",
                  'все 33 картинки урока 5 сохранены с SHA и сопоставлены с поверхностями (4 добавлены из примеров)', None),
        'L7.24': (X + 'test_lesson7_examples_are_registered_and_mapped_to_styles', 'diagnostics.catalogue',
                  "self.assertEqual(len(examples), 9)", "len(examples)", 'все 9 картинок урока 7 сохранены с SHA и сопоставлены со стилями', None),
        'L6.12': (X + 'test_lesson6_example_frames_are_registered', 'diagnostics.catalogue', None, None, None,
                  'Кадры всех 11 роликов-примеров (2–4 на ролик) и 5 скринов сохранены с SHA и описаны (presets/video/lesson6_examples.json); '
                  'целые ролики не скачивались — Notion отдаёт их только в плеере страницы.'),
    }
    for iid, (test, fn, assertion, observes, req, partial) in rows.items():
        r = by[iid]
        if partial:
            r.update(status='partial', decision=partial)
            r['implementation'] = dict(r['implementation'], tests=sorted(set(r['implementation'].get('tests', [])) | {test}))
            continue
        r.update(status='implemented', evidence=[dict(test=test, function=fn, assertion=assertion, observes=observes, requirement=req)],
                 implementation=dict(r['implementation'], tests=[test], functions=[fn],
                                     presets=['presets/surfaces.json' if iid == 'L5.25' else 'presets/diagnostics.json']))
        r.pop('decision', None)


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    have = {r['id'] for r in data['items']}
    for iid, source, title in ROWS:
        if iid in have:
            continue
        data['items'].append(dict(id=iid, source=source, title_ru=title, status='missing', default_in_mass=False,
                                  implementation=dict(commands=[], presets=[], tests=[], functions=[]),
                                  decision='Новая часть урока 6 (снята 19.10 вечером); маршрут ещё не построен.'))
    examples(data)
    mark(data)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('rows', len(data['items']))


if __name__ == '__main__':
    main()
