"""Idempotent part-B registry migration. Run only after behavioral tests pass."""
import ast
from copy import deepcopy
import re
from pathlib import Path
from core import read_json, write_json
from lesson_evidence import check, imports, qualified
from factory.tests import seed_lessons52

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'presets/lessons.json'
SOURCE='../AI generation/ai-kreativ-challenge/urok-10/attachments/Universal_B-Roll-Director_v2.md'
# Pure offline contracts only. Perceptual quality and unverified interfaces stay partial.
IMPLEMENTED={28,29,32,33,34,35,36,37,40,41,43,44,45,46,48,52,54,55,59,60,61,62,
             67,68,69,70,72,73,75,76,77,78,79,83,85,86,87,88,89,90,92,93,96,97,98,99,100,
             102,121,124,125,136,138,140,141}
REASONS={
    27:'Рабочие идеи, физические пути и расчёт риска; содержательная пригодность требует просмотра человеком.',
    30:'Четыре компилятора; H3, Omni/Custom и FLF остаются preview до проверки интерфейса.',
    31:'QA фактического PNG, зависимости, одобрение и SHA проверяются; качество реальной анимации не проверено.',
    38:'Все 17 полей сохраняются; свободный текст требует операторской интерпретации и точного request review.',
    39:'A–L и пояснения по-русски; технические дескрипторы и модельные токены сохранены по-английски.',
    42:'Метки и файлы связаны; реальные модельные UI-пространства H3/Elements требуют подтверждения.',
    47:'8–15 секунд и причина проверяются; фактическая длительность/исполнение геройской сцены не проверены.',
    49:'Материалы, свет и контакт в промпте; реализм готового изображения требует просмотра.',
    50:'Безликие композиции и общий герой заданы; случайные лица и анатомия проверяются после генерации.',
    51:'Чистый профиль и строгие отказы OCR; выборочный OCR не доказывает отсутствие надписей между кадрами.',
    53:'Два плановых запаса и отдельные наблюдения по фактическому клипу; реальный hold/loop не проверены.',
    56:'Kling/Elements роутер есть, неподтверждённые режимы только preview.',
    57:'H3 сохраняет своё имя и структуру, без подтверждённой схемы отправка запрещена.',
    58:'Seedance выбран по движению/референсам; исполнение движения не проверено.',
    63:'Независимые модульные шоты и ограничения проверены; монтажная пригодность требует просмотра.',
    64:'Модульная основа и один опциональный hero с fallback; сложный режим только preview.',
    65:'Один эпизод и осмысленные cuts с fallback; реальная генерация не проверена.',
    66:'Отдельный edit/continuation-контракт; прямое изменение источника доступно только как preview.',
    71:'Исходное состояние, действие и контакт заданы; фактическая физика не проверена.',
    74:'Сырой риск виден и снижение ограничено одной ступенью; эффективность модельной поправки требует живого подтверждения.',
    80:'Библия фиксирует свет/палитру/оптику; визуальная связность реального набора неизвестна.',
    81:'Пространственный контракт проверяется; соблюдение направления моделью не проверено.',
    82:'Нейтральные якоря и роль каждого файла; полезность минимального комплекта требует содержательного ревью.',
    84:'Метки привязаны к файлам; пользовательские native tags и Elements не становятся подтверждённым HF-транспортом.',
    91:'Источники звука и синхронизация заданы; реальный звук не проверен.',
    94:'Нет добавочной речи в компиляторе, QA сравнивает наблюдение; фактический звук требует просмотра/прослушивания.',
    95:'Закрытые губы при VO заданы; фактическое исполнение требует просмотра.',
    101:'Чистый wall-text всегда запрещает текст; точная строка отдельно проходит копи-гейт, поверхность и fallback, визуальное исполнение не подтверждено.',
    103:'Custom Multi-Shot и сумма времени работают в preview; совместимость реального интерфейса не подтверждена.',
    104:'Отдельные тела UI-шотов без wrapper; отправка этого режима остаётся запрещена.',
    105:'Реальные имена и bound-voice проверяются локально; Elements на сервисе не проверены.',
    106:'Однозначная дословная реплика с языком/манерой; синхронизация речи не проверена.',
    107:'Все пять H3-задач различаются; сервисная схема H3 не подтверждена.',
    108:'Три точных поля H3 проверены эталоном; сервисная схема H3 не подтверждена.',
    109:'Точный префикс и Picture 1; совпадение первого кадра реального H3-клипа неизвестно.',
    110:'Точный FL2VA-префикс и путь; фактические границы видео не проверены.',
    111:'L2VA-префикс с реальным временем/номером; сервисный режим не подтверждён.',
    112:'Возрастающие timestamps и отказы дублей проверены; фактические склейки H3 не проверены.',
    113:'Стабильные speaker-ID и дословные d-маркеры проверены; реальная речь H3 не проверена.',
    114:'Порядок шести секций H3 проверен; Full-Reference остаётся preview.',
    115:'Маркеры visible/audio типизированы; исполнение H3 не подтверждено.',
    116:'Прямой edit явно маркирован; реальная H3-правка пока только preview.',
    117:'Ограничения интерфейса блокируют неподдержанную задачу; рабочая схема H3 отсутствует.',
    118:'Потолки файлов H3 валидируются локально; подтверждённого транспортного контракта нет.',
    119:'Длительности измеряются, audio-only запрещён; реальная H3-схема не подтверждена.',
    120:'Назначения mixed refs заданы, native labels требуют подтверждения; реальное наследование не проверено.',
    122:'Storyboard наследование перечислено; реальное соблюдение не проверено.',
    123:'Конец источника и непрерывность заданы; реальное продолжение остаётся preview.',
    126:'Разные масштабы и композиции проверяются; реальный набор ещё не снят.',
    127:'Два безликих шота в идеях и отборе; реальные лица требуют просмотра.',
    128:'Есть конкретный шот среды; его уместность для нового тезиса требует человека.',
    129:'Только наблюдаемое действие синтетического демонстратора; не клиент и не доказательство результата.',
    130:'Две физически описанные метафоры; понятность зрителю и физика требуют проверки.',
    131:'Есть LOW pattern interrupt; реальное удержание внимания не измерено.',
    132:'Premium/UGC композиции есть; соответствие бренду и визуальное различие требуют ревью.',
    133:'Функции истории покрыты; убедительность монтажа не доказана офлайн.',
    134:'Вектор/пара перехода заданы; фактическая склейка не проверена.',
    135:'Каждый шот привязан к тезису; семантическую уместность свободного брифа оценивает человек.',
    137:'Точные диапазоны script_spans и дословные фразы проверяются; многофразовый сценарий без карты удерживает preview. Семантическую привязку задаёт оператор; автоматическое соответствие шотов произвольному сценарию не реализовано.',
    139:'Все 12 блоков проверяются и рендерятся; содержательная полнота под произвольный бриф требует ревью.',
}


def rows():
    result=[deepcopy(r) for r in seed_lessons52.rows() if int(r['id'].split('.')[1])>=27]
    for line in (ROOT/'REVIEW-53-r1.md').read_text(encoding='utf-8').splitlines():
        match=re.match(r'\| L10\.(\d+) \| (.*?) \| B:(\d+)',line)
        if match and int(match[1])>=33:
            result.append(dict(id='L10.'+match[1],title_ru=match[2],source=SOURCE+':'+match[3],default_in_mass=False))
    if len(result)!=115 or {r['id'] for r in result}!={f'L10.{n}' for n in range(27,142)}:
        raise ValueError('accepted B-roll review cohort changed')
    return result


def evidence(row):
    tree=ast.parse((ROOT/'tests/test_broll.py').read_text(encoding='utf-8'))
    names=imports(tree)
    n=row['id'].split('.')[1]
    method=next(t for t in ast.walk(tree) if isinstance(t,ast.FunctionDef) and t.name.startswith('test_l10_'+n+'_'))
    assignment=next(t for t in ast.walk(method) if isinstance(t,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='got' for x in t.targets))
    fn=qualified(assignment.value.func,names)
    test='factory.tests.test_broll.Broll.'+method.name
    base=dict(commands=['vif.py broll plan'],presets=['presets/broll.json'],functions=[fn],tests=[test])
    for assertion in ast.walk(method):
        if not isinstance(assertion,ast.Expr) or not isinstance(assertion.value,ast.Call) or not qualified(assertion.value.func,names).startswith('self.assert'):
            continue
        for arg in assertion.value.args:
            e=dict(test=test,function=fn,assertion=ast.unparse(assertion),observes=ast.unparse(arg),requirement=row['title_ru'])
            candidate=dict(row,implementation=base,evidence=[e])
            if not check(candidate):
                return base,[e]
    raise ValueError('no actual production result assertion for '+row['id'])


def mark(data):
    by_id={r['id']:r for r in data['items']}
    for baseline in rows():
        n=int(baseline['id'].split('.')[1])
        row=by_id.get(baseline['id'])
        if row is None:
            row=deepcopy(baseline);data['items'].append(row)
        elif any(row[k]!=baseline[k] for k in ('title_ru','source')):
            raise ValueError('frozen source/title changed: '+row['id'])
        implementation,proof=evidence(row)
        row.update(status='implemented' if n in IMPLEMENTED else 'partial',default_in_mass=False,implementation=implementation,evidence=proof)
        if n in IMPLEMENTED:row.pop('decision',None)
        else:row['decision']=REASONS[n]
    return data


def main():
    import lessons
    data=mark(read_json(REGISTRY))
    errors=lessons.validate(data['items'])
    if errors:raise ValueError(errors)
    write_json(REGISTRY,data)
    print(lessons.coverage(data['items'],10))


if __name__=='__main__':main()
