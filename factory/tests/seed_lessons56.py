"""Идемпотентная миграция реестра: урок 12. Старые уроки не меняются. Приём implemented только с поведенческим тестом."""
import ast
from copy import deepcopy
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import read_json, write_json  # noqa: E402
from lesson_evidence import check, imports, qualified  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
LESSON = ROOT / '../AI generation/ai-kreativ-challenge/urok-12/lesson.md'
SOURCE = '../AI generation/ai-kreativ-challenge/urok-12/lesson.md'
TESTS = 'tests/test_lesson12.py'

# Приёмы вне нумерации U12: что завод добавил к уроку, строка конспекта с форматом или маршрутом.
EXTRA = {
    26: ('Формат «выступление на сцене»', '- **Выступление на сцене'),
    27: ('Формат «ток-шоу»', '- **Ток-шоу'),
    28: ('Вымышленный человек не выдаёт себя за эксперта и клиента', 'Вымышленный человек не хвалит'),
    29: ('Линтер досье по ролям реплик', 'Обещание совпадает с первым экраном'),
    30: ('Денежные ворота: реплики утверждены, сумма по «go»', 'Вымышленный человек не хвалит'),
    31: ('Бесплатный черновик с голосом', '## Что видно на примерах'),
    32: ('Монтаж настоящих клипов по последнему слову, с плашкой и подписями', '- **Подкаст (9 роликов'),
    33: ('Приложение HeyGen video-podcast-v2 как ручной путь', '1. **Самый удобный путь'),
}
# Причины partial: честно, что не доказано или не сделано.
REASONS = {
    3: 'Реплики только на английском: рынок США. Предупреждения про другой язык не нужно, пока нет другого языка; живая проверка речи — английский Kling 3.0, 6 клипов дословно.',
    6: 'Адаптирует сценарий Claude руками, завод проверяет итог линтером и утверждением Max; монолог в диалог автоматически не превращается.',
    7: 'Без повторов, оба говорят, без званий и выдуманного опыта — проверяется; «одна мысль на реплику» и разговорность машина не оценивает, смотрит Max.',
    9: 'Родная речь модели проверена на 6 клипах. Свой звук через Intone оценён (9 кр./с), платный провод не подключён: CLI не принимает character_images файлами; голосовые образцы в Seedance не подключены.',
    12: 'Промпты person_A и person_B есть, но нужны только при отдельной привязке лиц. Маршрут turns держит лицо первым кадром; 4 вида и лист из 6 видов не собираются.',
    18: 'Первый кадр работает. Элементы Kling и голоса элементов через Higgsfield недоступны по снимку 19.10.2026 (start_image, duration, mode, sound).',
    19: 'Первый кадр и параметры подключены, живьём Seedance для этого формата не снимался; отдельные картинки героев и комнаты как референсы не привязываются, чтобы роли не спорили.',
    21: 'Приоритет работает только в простом виде: один кадр на клип. При нескольких референсах конфликт не разбирается, потому что их не отправляем.',
    26: 'План, кадры и промпт формата работают; живого ролика со сцены нет, вердикта Max нет.',
    27: 'План, кадры и промпт формата работают; живого ролика ток-шоу нет, вердикта Max нет.',
    33: 'Claude не заводит аккаунты: это ручной путь Max, в заводе только описание. Вход в HeyGen 04.11.2026 не выполнен.',
}
TEST_NAMES = {}


def rows():
    lines = (ROOT / SOURCE).read_text(encoding='utf-8-sig').splitlines()
    result = []
    for number, line in enumerate(lines, 1):
        match = re.match(r'- \*\*U12\.(\d+) ([^*]+?)[:.]?\*\*', line)
        if match:
            n = int(match[1])
            result.append(dict(id='L12.%d' % n, title_ru=match[2].strip(), source='%s:%d' % (SOURCE, number), default_in_mass=False))
    if {r['id'] for r in result} != {'L12.%d' % n for n in range(1, 26)}:
        raise ValueError('lesson 12 rules changed')
    for n, (title, marker) in EXTRA.items():
        number = next((i for i, line in enumerate(lines, 1) if marker in line), None)
        if number is None:
            raise ValueError('marker not found: ' + marker)
        result.append(dict(id='L12.%d' % n, title_ru=title, source='%s:%d' % (SOURCE, number), default_in_mass=False))
    return result


def evidence(row):
    n = row['id'].split('.')[1]
    tree = ast.parse((ROOT / TESTS).read_text(encoding='utf-8'))
    names = imports(tree)
    method = next((t for t in ast.walk(tree) if isinstance(t, ast.FunctionDef) and t.name.startswith('test_l12_' + n + '_')), None)
    base = dict(commands=[], presets=['presets/podcast.json'], functions=[], tests=[])
    if method is None:
        return base, []
    assignment = next(t for t in ast.walk(method) if isinstance(t, ast.Assign) and any(isinstance(x, ast.Name) and x.id == 'got' for x in t.targets))
    call = assignment.value
    while not isinstance(call, ast.Call):
        call = call.value
    fn = qualified(call.func, names)
    test = 'factory.tests.test_lesson12.Lesson12.' + method.name
    base = dict(commands=[], presets=['presets/podcast.json'], functions=[fn], tests=[test])
    for assertion in ast.walk(method):
        if not isinstance(assertion, ast.Expr) or not isinstance(assertion.value, ast.Call) or not qualified(assertion.value.func, names).startswith('self.assert'):
            continue
        for arg in assertion.value.args:
            proof = dict(test=test, function=fn, assertion=ast.unparse(assertion), observes=ast.unparse(arg), requirement=row['title_ru'])
            if not check(dict(row, implementation=base, evidence=[proof])):
                return base, [proof]
    raise ValueError('No behavioral assertion for ' + row['id'])


def mark(data):
    by = {r['id']: r for r in data['items']}
    for baseline in rows():
        n = int(baseline['id'].split('.')[1])
        row = by.get(baseline['id'])
        if row is None:
            row = deepcopy(baseline)
            data['items'].append(row)
        elif any(row[k] != baseline[k] for k in ('source', 'title_ru')):
            raise ValueError('source/title drift')
        implementation, proof = evidence(row)
        partial = n in REASONS or not proof
        row.update(status='partial' if partial else 'implemented', default_in_mass=False, implementation=implementation, evidence=proof)
        if partial:
            row['decision'] = REASONS.get(n, 'Поведенческого теста пока нет.')
        else:
            row.pop('decision', None)
    return data


def main():
    import lessons
    data = mark(read_json(REGISTRY))
    errors = lessons.validate(data['items'])
    if errors:
        raise ValueError(errors)
    write_json(REGISTRY, data)
    print(lessons.coverage(data['items'], 12))


if __name__ == '__main__':
    main()
