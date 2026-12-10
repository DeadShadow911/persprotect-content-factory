"""The lesson's eight-question intake. Answers are saved locally; copy stays bank-bound."""
from copy import deepcopy
from pathlib import Path
from core import read_json,write_json
from prompt_builder import load_presets

STATIC=[('layout','Нужен референс раскладки? no или ID референса.'),
        ('product','Какой продукт/оффер? Выберите направление из банка.'),
        ('persona','Кто зритель: выберите персону с возрастом и болью.'),
        ('promise','Какой ключевой результат? Выберите ID банковского хука.'),
        ('style','Какой визуальный профиль использовать?'),
        ('format','Какой формат: 1:1, 4:5 или 9:16? CTA — из банка выбранного направления.'),
        ('disclaimer','Нужен дисклеймер? no; новый текст требует отдельного утверждения в банке.'),
        ('language','Какой язык текста? English доступен в текущем банке.')]


def compile_static(answers):
    import concepts as C
    import explore as E
    from production import configure
    import refs
    p=configure(load_presets(),3)
    angle=answers['product'];hook=next((h for h in p['hooks'] if h['id']==answers['promise'] and h['angle']==angle and h.get('use',True) and h.get('status')!='draft'),None)
    profile=next((r for r in p['visual_profiles'] if r['id']==answers['style']),None)
    if not hook or not profile or answers['persona'] not in profile['personas']:raise ValueError('choose a compatible bank hook, profile and persona')
    if answers['disclaimer']!='no' or answers['language']!='English':raise ValueError('current bank supports English without unsolicited disclosures')
    pool=E.candidate_values(p,[profile],[hook],0).get(profile['id'],[])
    v=next((v for v in pool if v['persona']==answers['persona'] and answers['format'] in p['formats'][v['format']]['ratios']),None)
    if not v:raise ValueError('no compatible static format for these answers')
    v=deepcopy(v);v['ratio']=answers['format']
    s=C.resolve_snapshot(p,{'awareness':(hook.get('awareness') or ['PA'])[0]},v,'lesson_quiz')
    s.update(exploration_profile=deepcopy(profile),composition_mode='controlled',brand='off')
    if answers['layout']!='no':
        s.update(refs=refs.resolve([answers['layout']+':layout']),composition_mode='layout_ref')
    return C.plan_snapshot_items(p,[(None,None,dict(effective_snapshot=s,profile_id=profile['id']))],1,'AIF',False,'chatgpt')[0]


def static_step(path,key=None,value=None):
    path=Path(path);data=read_json(path,dict(answers={}))
    answers=data['answers'];pending=[q for q in STATIC if q[0] not in answers]
    if key is not None:
        if not pending or pending[0][0]!=key or not isinstance(value,str) or not value.strip():raise ValueError('answer the current question first')
        answers[key]=value.strip();pending=pending[1:]
    result=dict(done=not pending,questions=[dict(key=pending[0][0],question=pending[0][1])] if pending else [],answers=deepcopy(answers))
    if not pending:result['item']=compile_static(answers)
    write_json(path,data)
    return result
