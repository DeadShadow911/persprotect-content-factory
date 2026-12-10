"""Идемпотентная миграция реестра: уроки волны 57 (13–17). Старые уроки не меняются. Приём implemented только с поведенческим тестом.

Строки урока: «- **U13.N …:**» (правила урока) и «- **F13.N …:**» (правила завода сверх урока) в конспекте урока.
Тест приёма — метод `test_l13_N_…` в файле тестов урока: в нём `got = <вызов кода завода>` и проверка, которая от него зависит.
"""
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

LESSONS = {
    13: dict(
        source='../AI generation/ai-kreativ-challenge/urok-13/lesson.md',
        tests='tests/test_lesson13.py', module='factory.tests.test_lesson13', cls='Lesson13',
        presets=['presets/infographics.json'], count=18,
        reasons={
            3: 'Образцы урока разобраны в восемь скелетов, их рисует браузер с точным текстом. Свои картинки-референсы завод в генератор не '
               'отправляет: генеративный путь пока выдаёт только промпт (`infographic show`), отправка в ChatGPT не подключена.',
            4: 'Восемь из девяти образцов урока. «Горы с распорядком дня» не строятся: распорядка у продукта нет, сочинять его нельзя; '
               'волнистые слои собраны как пирамида ровных слоёв.',
            9: 'Мелкие проценты по типам, как у автора, не рисуются: таких данных у продукта нет. Числа — только публичная статистика '
               'из досье с источником на картинке (F13.13).',
            12: 'Запрос для диалога (`infographic brief`) и проверка ответа модели (`infographic import`) есть; сам разговор с ChatGPT '
                'ведёт человек, живьём на 23.11.2026 не проверялся.',
        }),
    14: dict(
        source='../AI generation/ai-kreativ-challenge/urok-14/lesson.md',
        tests='tests/test_lesson14.py', module='factory.tests.test_lesson14', cls='Lesson14',
        presets=['presets/rescue.json'], count=16,
        reasons={
            2: 'Sync LipSync Pro 2 есть только на fal и WaveSpeed, ключа у завода нет: завод советует его для ролика без склеек и даёт '
               'адрес, запустить сам не может.',
            3: 'Sync Lipsync 3 есть в Higgsfield (`sync_so`, проверено 23.11.2026), запрос собирается с полями input_video/input_audio; '
               'консольная отправка завода этих полей не знает, живого запуска не было. Veed 2 — только fal.',
            4: 'Pixverse Lipsync — только fal и WaveSpeed, ключа нет: завод ставит его первым, когда лицо закрыто руками, но запускает человек.',
            7: 'Ровный шум и гул бесплатный шумодав убирает (живой прогон 23.11: фон −41,9 → −56,3 дБ, речь цела). Музыку под речью '
               'убирают только дорожки: запрос separate_stems собирается, живьём не запускался.',
            8: 'Немой ролик получает одобренную Max музыку из реестра (живой прогон 23.11). Генераторы звуков по видео (Kling, Pixverse, '
               'CassetteAI, Freepik) — только вручную.',
            9: 'Запрос смены голоса (`voice_change` в Higgsfield) собирается, живьём не запускался; новый голос слушает человек.',
            10: 'Перевод собирается как дубляж ElevenLabs + Sync Lipsync 3 в Higgsfield, HeyGen — ручной путь; живьём не запускалось.',
        }),
    15: dict(
        source='../AI generation/ai-kreativ-challenge/urok-15/lesson.md',
        tests='tests/test_lesson15.py', module='factory.tests.test_lesson15', cls='Lesson15',
        presets=['presets/callout.json'], count=17,
        reasons={
            4: 'Промпт в строгом формате урока собирается (`callout show`), но генерация по своим картинкам-референсам не подключена: '
               'варианты рисует браузер на одобренных фото.',
            5: 'Вид B («CALLING ALL») линтер блокирует по решению Max 02.10.2026; все варианты вида A длиннее 8 слов; вид D готов только '
               'черновиками (`callout drafts`) до одобрения Max. Живые образцы — вид C («For …»).',
            11: 'Вопросы урока заменены пресетом и досье (продукт, ситуации, факты, кнопка); интервью по одному вопросу не сделано.',
        }),
    16: dict(
        source='../AI generation/ai-kreativ-challenge/urok-16/lesson.md',
        tests='tests/test_lesson16.py', module='factory.tests.test_lesson16', cls='Lesson16',
        presets=['presets/mascot_story.json', 'presets/mascot_scripts.json'], count=17,
        reasons={
            4: 'Вопросы урока (продукт, для кого, пожелания) не задаются по одному: продукт и аудитория берутся из досье, убеждения — из пресета.',
            8: 'Из шести самопроверок машина проверяет две (продукт как способ увидеть, разность версий) и порядок шагов; жёсткость приговора, '
               'замкнутость цикла, смену причины и контраст «до/после» оценивает человек.',
            9: 'Планку качества (история реального человека, сильна без названия продукта) оценивает человек; машина ловит только одинаковые версии.',
            10: 'Промпт листа персонажа собирается, мета-промпт урока (вложение 29,6 КБ) не скачан — нужен «да» Max; лист не генерировался.',
            11: 'Промпты клипов собираются по сценарию и пределу модели, вложение-генератор урока не скачано; клипы не генерировались (кредиты по «go»).',
            12: 'Черновики пишет Claude (модель с рассуждением); путь через ChatGPT и выбор модели в заводе не подключены.',
        }),
    17: dict(
        source='../AI generation/ai-kreativ-challenge/urok-17/lesson.md',
        tests='tests/test_lesson17.py', module='factory.tests.test_lesson17', cls='Lesson17',
        presets=['presets/longread.json', 'presets/longread_posts.json'], count=17,
        reasons={
            8: 'Десяти персон на выбор нет: три персоны берутся из presets/personas.json, у каждого варианта своя.',
            10: 'Промпт картинки пишется к каждому посту, но в превью — одобренное фото реестра; генерация картинки по промпту не запускалась.',
            12: 'Вопрос «продукт и люди одним сообщением» не задаётся: продукт и аудитория — из досье и пресетов.',
        }),
}


def rows(n):
    cfg = LESSONS[n]
    lines = (ROOT / cfg['source']).read_text(encoding='utf-8-sig').splitlines()
    result = []
    for number, line in enumerate(lines, 1):
        match = re.match(r'- \*\*[UF]%d\.(\d+) ([^*]+?)[:.]?\*\*' % n, line)
        if match:
            result.append(dict(id='L%d.%s' % (n, match[1]), title_ru=match[2].strip(), source='%s:%d' % (cfg['source'], number),
                               default_in_mass=False))
    if {r['id'] for r in result} != {'L%d.%d' % (n, k) for k in range(1, cfg['count'] + 1)}:
        raise ValueError('lesson %d rules changed' % n)
    return result


def evidence(n, row):
    cfg = LESSONS[n]
    k = row['id'].split('.')[1]
    tree = ast.parse((ROOT / cfg['tests']).read_text(encoding='utf-8'))
    names = imports(tree)
    method = next((t for t in ast.walk(tree) if isinstance(t, ast.FunctionDef) and t.name.startswith('test_l%d_%s_' % (n, k))), None)
    base = dict(commands=[], presets=list(cfg['presets']), functions=[], tests=[])
    if method is None:
        return base, []
    assignment = next(t for t in ast.walk(method) if isinstance(t, ast.Assign) and any(isinstance(x, ast.Name) and x.id == 'got' for x in t.targets))
    call = assignment.value
    while not isinstance(call, ast.Call):
        call = call.value
    fn = qualified(call.func, names)
    test = '%s.%s.%s' % (cfg['module'], cfg['cls'], method.name)
    base = dict(commands=[], presets=list(cfg['presets']), functions=[fn], tests=[test])
    for assertion in ast.walk(method):
        if not isinstance(assertion, ast.Expr) or not isinstance(assertion.value, ast.Call) or not qualified(assertion.value.func, names).startswith('self.assert'):
            continue
        for arg in assertion.value.args:
            proof = dict(test=test, function=fn, assertion=ast.unparse(assertion), observes=ast.unparse(arg), requirement=row['title_ru'])
            if not check(dict(row, implementation=base, evidence=[proof])):
                return base, [proof]
    raise ValueError('No behavioral assertion for ' + row['id'])


def mark(data, lessons=None):
    by = {r['id']: r for r in data['items']}
    for n in lessons or sorted(LESSONS):
        reasons = LESSONS[n]['reasons']
        for baseline in rows(n):
            k = int(baseline['id'].split('.')[1])
            row = by.get(baseline['id'])
            if row is None:
                row = deepcopy(baseline)
                data['items'].append(row)
                by[row['id']] = row
            elif any(row[key] != baseline[key] for key in ('source', 'title_ru')):
                raise ValueError('source/title drift')
            implementation, proof = evidence(n, row)
            partial = k in reasons or not proof
            row.update(status='partial' if partial else 'implemented', default_in_mass=False, implementation=implementation, evidence=proof)
            if partial:
                row['decision'] = reasons.get(k, 'Поведенческого теста пока нет.')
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
    for n in sorted(LESSONS):
        print(lessons.coverage(data['items'], n))


if __name__ == '__main__':
    main()
