"""Russian A–L presentation; English remains inside prompt/descriptor blocks."""
from broll import preset

JOBS_RU={'hook':'хук','establish':'среда','proof':'наблюдаемое свидетельство','feature':'свойство через метафору',
         'process':'процесс','human reaction':'эмоциональная реакция','transition':'переход','pattern interrupt':'неожиданный кадр',
         'payoff':'завершение','CTA background':'фон для отдельно согласованного CTA'}
SCALES_RU={'wide':'общий план','medium':'средний план','close':'крупный план','macro':'макро'}
CAMERA_RU={'static':'неподвижная камера','push':'медленное приближение','pull':'медленное отдаление',
           'pan':'медленная панорама вправо','tilt':'медленный наклон вниз','truck':'небольшое смещение вправо',
           'orbit':'сдержанная дуга','tracking':'спокойное сопровождение вправо','focus':'один перевод фокуса','handheld':'микродвижение камеры в руке'}
PATHS_RU={
 'S01':('Телефон лежит экраном вниз внизу кадра','Телефон неподвижен в прежнем месте','Пустая стена занимает верхние две трети'),
 'S02':('Край занавески висит у окна над рабочим столом','Занавеска снова неподвижна','Стол и большая пустая стена, занавеска слева'),
 'S03':('Рука держит карандаш над закрытым блокнотом','Карандаш лежит рядом, рука неподвижна','Рукав и стол внизу; лицо вне кадра'),
 'S04':('Пустой конверт наполовину выступает из непрозрачной папки','Конверт скрыт под папкой','Конверт и край папки крупно'),
 'S05':('Одна пустая карточка лежит в центре участка стола','Центр свободен, карточка остановилась справа','Карточка макро, движение вправо'),
 'S06':('Плечи сидящего демонстратора слегка подняты','Плечи расслаблены и неподвижны','Вид сзади через плечо, лицо вне кадра'),
 'S07':('Демонстратор смотрит вниз на перевёрнутый телефон','Взгляд на закрытом блокноте, губы сомкнуты','Частичный профиль; телефон внизу'),
 'S08':('Одна простая коробка стоит с открытой крышкой','Крышка закрыта; прямоугольник соответствует карточке S05','Крышка крупно, закрытие вправо'),
 'S09':('Рука держит затемнённый телефон экраном от камеры','Телефон удерживается неподвижно','Через плечо, экран остаётся нечитаемым'),
 'S10':('Рука держит матовую кружку над подставкой','Кружка устойчиво стоит на подставке','Непрозрачная кружка крупно, содержимое не видно'),
 'S11':('Мягкая тень занавески лежит на текстуре стола','Тень останавливается на той же поверхности','Макро матового дерева без маркировок'),
 'S12':('Край рукава слегка приподнят над столом','Рукав лежит неподвижно под свободной стеной','Общий план пустой стены, реквизит внизу'),
 'S13':('Немаркированная папка лежит близко к центру стола','Папка остановилась справа','Общий план, папка движется вправо под пустой стеной'),
 'S14':('Два синтетических демонстратора сидят напротив с одним телефоном','Получатель устойчиво держит телефон','Средний план двух людей и отражающей перегородки')}


def shot_ru(s):
    original=next((x for x in preset()['ideas'] if x['id']==s['id']),None)
    if original and all(s[k]==original[k] for k in ('initial','action','end','framing')):
        return PATHS_RU[s['id']]
    if all(s.get(k) for k in ('initial_ru','end_ru','composition_ru')):
        return s['initial_ru'],s['end_ru'],s['composition_ru']
    raise ValueError('custom shot needs Russian initial_ru, end_ru and composition_ru for the A–L report')


def render(plan):
    from broll_plan import verify, check
    from broll_prompts import compile_images, compile_video
    from broll_refs import reference_plan
    verify(plan, allow_preview=True)
    preflight = check(plan)
    b,r=plan['brief'],plan['routing']
    summary=[f"Цель: {b['objective']}",f"Аудитория: {b['audience']}",f"Тема: {b['topic']}",f"Тон: {b['tone']}",
             f"Показать: {b['must_show']}",f"Исключить: {b['must_avoid']}",f"Площадка / формат / клип: {b['platform']} / {b['ratio']} / {b['duration']} с",
             'Приняты умолчания для '+str(len(b['assumptions']))+' полей; подготовка не разрешает расход.']
    summary += preflight.get('unresolved',[])
    sections=[('A) ЧТО Я ПОНЯЛ','\n'.join('- '+x for x in summary)),
              ('B) РЕКОМЕНДАЦИЯ ПО МОДЕЛИ И РЕЖИМУ',f"Модель: {r['model']}; режим: {r['mode']}; архитектура: {r['architecture']}; звук: {r['audio']}.\n\n{r['why_ru']} {r['limitation_ru']}\n\nЗапасной путь: {r['fallback_ru']}")]
    roles={'CHAR':'Герой — синтетический демонстратор','PRODUCT':'Продукт — веб-сервис, без физической упаковки',
           'PROP':'Предмет — реквизит','LOCATION':'Рабочее место и геометрия','WARDROBE':'Одежда и складки ткани'}
    continuity=[]
    for e in plan['continuity']['entities']:
        continuity.append(f"- {e['id']}: {roles[e['id'].split('-')[0]]}. Шоты: {', '.join(e['shots'])}. Каноническая строка для промптов: `{e['descriptor']}`.")
    sections.append(('C) ПОСТОЯНСТВО','\n'.join(continuity)+'\n\nЕдиный свет слева, спокойная нейтральная палитра, естественные материалы. Направление вправо, рабочая рука правая. Источник — планируемые синтетические якоря; разрешено менять масштаб, дрейф внешности запрещён.'))
    refs=[]
    graph=reference_plan(plan)
    for node in graph['nodes']:
        refs.append(f"- {node['id']}: {node['purpose_ru']}. Наследовать: {'исходное состояние и композицию' if node['needs_bible'] else 'постоянные признаки сущности'}. Игнорировать: посторонние детали. Зависимости: {', '.join(node['depends_on']) or 'нет'}. Реальный файл и метка модели появятся после QA; сейчас это план.")
    sections.append(('D) КАРТА РЕФЕРЕНСОВ','\n'.join(refs)))
    sections.append(('E) ИДЕИ B-ROLL + РИСК','\n'.join(f"- {s['risk']['label']} [{s['risk']['raw']}] {s['title_ru']} — {s['action_ru']}; задача: {JOBS_RU[s['job']]}; {s['mode']}. {s['reason_ru']}" for s in plan['ideas'])))
    shots=[]
    for s in plan['shots']:
        initial,end,composition=shot_ru(s)
        fallback=(s['fallback'] or {}).get('id','не требуется')
        shots.append(f"**{s['id']} — {s['title_ru']}**\n\nЗадача: {JOBS_RU[s['job']]}; связь с VO: {s['script_phrase'] or 'без VO'}. Риск: {s['risk']['raw']} / {s['risk']['adjusted']}. {s['mode']}, {s['duration']} с, {s['ratio']}.\n\nДо: {initial}. Действие: {s['action_ru']}. После: {end}. Запас в начале/конце: {s['handles'][0]} / {s['handles'][1]} с. Камера: {', '.join(CAMERA_RU[x] for x in s['camera_moves'])}; {SCALES_RU[s['scale']]}. {composition}. Мягкий свет слева, естественный вес и контакт. Кадры: {s['id']}-START"+(' и '+s['id']+'-END' if s['mode']=='FL2V' else '')+f"; звук: {s['audio']['mode']}. Брак: {', '.join(s['failure_ru'])}. Запасной шот: {fallback}.")
    sections.append(('F) ФИНАЛЬНЫЙ ШОТЛИСТ','\n\n'.join(shots)))
    sections.append(('G) ПЛАН IMAGE-FIRST','\n'.join(f'{i+1}. {x}' for i,x in enumerate(plan['image_first']))+ ('\n\nВ этом примере T2V выбран явно; для I2V все перечисленные допуски обязательны.' if b['mode']=='T2V' else '')))
    images=compile_images(plan)
    sections.append(('H) KEYFRAME IMAGE PROMPTS','\n\n'.join(f"SHOT {s['id']} — KEYFRAME PURPOSE: {s['purpose']}\n\nIMAGE PROMPT:\n{s['prompt']}\n\nSHOT-SPECIFIC NEGATIVES: {s['negative_additions']}" for s in images['shots'])+'\n\nGLOBAL NEGATIVES:\n'+images['global_negatives']))
    video=[]
    for s in plan['shots']:
        compiled=compile_video(plan,s['id'])
        video.append(f"SHOT / SEQUENCE {s['id']}\nMODEL: {compiled['model']}\nMODE: {compiled.get('task',s['mode'])}\nDURATION / ASPECT: {s['duration']}s / {s['ratio']}\nREFERENCES: "+(', '.join(x['label'] for x in compiled['references']) or 'N/A — inputs pending for image-first')+f"\nNATIVE AUDIO: {s['audio']['mode']}\n\nVIDEO PROMPT:\n{compiled['prompt']}\n\nHARD CONSTRAINTS:\n{compiled['hard_constraints']}\n\nМонтаж: сохранить устойчивый вход и выход; стык пока не проверен.")
    sections.append(('I) MODEL-NATIVE VIDEO PROMPTS','\n\n'.join(video)))
    cuts={'match cut':'склейка по форме/движению','clean hold':'спокойная выдержка'}
    transition='Переход вправо: S05 → S08. ' if {'S05','S08'} <= {s['id'] for s in plan['shots']} else 'Переходы внутри эпизода следуют его таймлайну. '
    sections.append(('J) МОНТАЖНАЯ СХЕМА','\n'.join(f"- {s['id']}: {JOBS_RU[s['job']]}; {cuts[s['edit']['cut']]}; полезный участок {s['edit']['usable'][0]}–{s['edit']['usable'][1]} с; звук {'удалить' if s['edit']['audio']=='remove' else 'приглушить'}; {'можно убрать' if s['edit']['optional'] else 'опорная вставка'}." for s in plan['shots'])+'\n\n'+transition+'Для фона выбран '+str(plan['selected_background'])+'. Чистый конец не доказывает цикл; повтор/pingpong выбирается отдельно.'))
    sections.append(('K) QC И RETRY LADDER','Структурная самопроверка '+preflight['status']+': бриф/режим, постоянство, нагрузка, физические состояния, звук, монтаж, текст/UI. Это не оценка готового видео.\n'+
                     '\n'.join(preflight.get('unresolved',[]))+'\n'+ '\n'.join('- '+x['failure_ru']+': '+x['fix_ru'] for x in plan['retry'])+'\n\nУпрощать сначала движение или камеру. Сохранить успешные якоря, точную речь, свободную зону и чистый кадр. Менять одну группу параметров; повторная оплата требует нового решения.'))
    sections.append(('L) ЧТО МОЖНО ПРИСЛАТЬ ДАЛЬШЕ','\n'.join('- '+x for x in plan['missing']) if plan['missing'] else 'Существенных вопросов к брифу нет. Для I2V далее нужны реальные кадры, QA и решение Max. Шаблон следующего ответа: кадр / проверенный SHA / решение.'))
    return '\n\n'.join('## '+name+'\n\n'+body for name,body in sections)+'\n'
