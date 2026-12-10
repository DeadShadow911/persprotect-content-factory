"""Idempotent L11 registry migration; older lessons are byte-for-value unchanged."""
import ast
from copy import deepcopy
from pathlib import Path
import re
from core import read_json, write_json
from lesson_evidence import check, imports, qualified

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'presets/lessons.json'
SOURCE='../AI generation/ai-kreativ-challenge/urok-11/lesson.md'
IMPLEMENTED={1,3,5,6,7,8,9,10,11,12,17,18,23,24,25,26,28,29,31,32,34,36}
FIX1_TESTS={7:'test_review_8_pair_and_angle_preserve_independent_answers',
            23:'test_review_6_h163_h164_word_limit',25:'test_review_5_compatible_placement_and_light',
            26:'test_review_7_two_and_three_concepts_collect_pairs'}
REASONS={
    44:'fix1 требует дословный фотографический master prompt; illustration отклоняется до отдельного шаблона и review.',
    2:'Связь состояний и same/changed заморожены; совпадение героя на реальном изображении подтверждает человек.',
    4:'Контекстные варианты и shortage работают; для закрытых подписей, отдельных логик, CTA и числа концептов меньше трёх допустимых примеров.',
    13:'Парный кастинг и инварианты есть в каталоге/черновиках; разные люди и содержательная непрерывность требуют одобренной пары и просмотра.',
    14:'Каталог снимаемых сцен и обе постановки работают; не весь набор окружений урока доступен и живое качество не проверено.',
    15:'Конкретные действия и запрет гарантированных результатов проверяются; исполнение процесса моделью неизвестно.',
    16:'Безбрендовый нечитаемый экран поддержан; точный UI и соответствие реальному состоянию продукта не проверены.',
    19:'План и компилятор передают размещение; соблюдение размещения на реальном PNG требует человека, упаковка запрещена.',
    20:'Без референса работает безбрендовый fallback; точный UI удержан до утверждённого снимка состояния, даты, воронки и SHA.',
    21:'Словарь и банковское происхождение реализованы; реальных датированных решений Max по подписям нет.',
    22:'Явный выбор them_us проверяется отдельно; разрешение Max на эти строки и сравнение отсутствует.',
    27:'План различает постановки и отклоняет дубли; заметное смысловое отличие реальных изображений ещё не подтверждено.',
    30:'Геометрия, реальные OCR-слова и заявленные action regions проверяются; фактическое сохранение смысла обрезкой оценивает человек.',
    33:'Промпт и рубрика критика охватывают руки/анатомию/отражения/материалы/свет; живой реализм неизвестен.',
    35:'Раздельные текстовые/визуальные правила и freeze работают; интерпретация подразумеваемого результата требует просмотра.',
    37:'Связанные SHA textless/final и обязательный blind yes реализованы; реального слепого просмотра человеком не было.',
    38:'Измеряются маска букв, высота 360 px и локальный контраст; реальные мобильные картинки и иерархия ещё не проверены.',
    39:'Новая копия на одобренной подложке без генерации реализована; static_edit не поддерживает две подписи/парного героя как связанный контракт.',
    40:'Категории и ограничения примеров описаны; исходные 32 изображения и четыре результата недоступны, перенос полного корпуса не подтверждён.',
    41:'Допустимая смена night/day документирована; активная адаптация спальни не добавлена без подтверждения смысла для PersProtect.',
    42:'Нейтральная адаптация внимания helping_parent поддержана; живое прочтение без текста и исходная мать/ребёнок не проверены.',
    43:'Пара действий в офисе работает без пузырей; утверждённых дополнительных реплик и живого результата нет.',
    45:'Протокол короткого слепого просмотра с SHA есть; понимание за секунду и рекламная эффективность офлайн не доказаны.'}


def rows():
    result=[]
    for line in (ROOT/'REVIEW-54-r1.md').read_text(encoding='utf-8').splitlines():
        match=re.match(r'\| L11\.(\d+) \| (.*?) · У:(\d+)(?:,\d+)* \|',line)
        if match:
            result.append(dict(id='L11.'+match[1],title_ru=match[2],source=SOURCE+':'+match[3],default_in_mass=False))
    if len(result)!=45 or {r['id'] for r in result}!={f'L11.{n}' for n in range(1,46)}:
        raise ValueError('accepted lesson 11 cohort changed')
    return result


def evidence(row):
    n=row['id'].split('.')[1];fix=int(n) in FIX1_TESTS
    module='test_comparison_fix1' if fix else 'test_comparison'
    tree=ast.parse((ROOT/('tests/'+module+'.py')).read_text(encoding='utf-8'))
    names=imports(tree)
    method=next(t for t in ast.walk(tree) if isinstance(t,ast.FunctionDef) and
                (t.name==FIX1_TESTS[int(n)] if fix else t.name.startswith('test_l11_'+n+'_')))
    assignment=next(t for t in ast.walk(method) if isinstance(t,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='got' for x in t.targets))
    fn=qualified(assignment.value.func,names)
    test='factory.tests.'+module+('.Fix1.' if fix else '.Comparison.')+method.name
    base=dict(commands=['factory.py comparison plan --pair diy_kitchen_table --labels none --dry-run'],
              presets=['presets/comparisons.json'],functions=[fn],tests=[test])
    for assertion in ast.walk(method):
        if not isinstance(assertion,ast.Expr) or not isinstance(assertion.value,ast.Call) or not qualified(assertion.value.func,names).startswith('self.assert'):
            continue
        for arg in assertion.value.args:
            proof=dict(test=test,function=fn,assertion=ast.unparse(assertion),observes=ast.unparse(arg),requirement=row['title_ru'])
            if not check(dict(row,implementation=base,evidence=[proof])): return base,[proof]
    raise ValueError('No behavioral assertion for '+row['id'])


def mark(data):
    by={r['id']:r for r in data['items']}
    for baseline in rows():
        n=int(baseline['id'].split('.')[1]);row=by.get(baseline['id'])
        if row is None:
            row=deepcopy(baseline);data['items'].append(row)
        elif any(row[k]!=baseline[k] for k in ('source','title_ru')): raise ValueError('source/title drift')
        implementation,proof=evidence(row)
        row.update(status='implemented' if n in IMPLEMENTED else 'partial',default_in_mass=False,
                   implementation=implementation,evidence=proof)
        if n in IMPLEMENTED:row.pop('decision',None)
        else:row['decision']=REASONS[n]
    return data


def main():
    import lessons
    data=mark(read_json(REGISTRY));errors=lessons.validate(data['items'])
    if errors:raise ValueError(errors)
    write_json(REGISTRY,data);print(lessons.coverage(data['items'],11))


if __name__=='__main__':main()
