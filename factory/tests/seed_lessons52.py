"""Idempotent L10 inventory from accepted critic r1. Run LAST after wave 51.

No live-media claim is promoted by mock evidence. This migration owns part A;
part B status/evidence belongs to seed_lessons53 and is never overwritten here.
"""
import ast
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'presets/lessons.json'
SOURCE='../AI generation/ai-kreativ-challenge/urok-10/lesson.md'
TEST='factory.tests.test_wall_text.WallText.'
IMPLEMENTED={8,9,12,15,24,25}
MISSING_REASON='вложение B-roll-помощника не скачано'
PARTIAL={
 1:'Рабочий видеовход и реестр; lifestyle-пригодность требует просмотра, реальный MP4/OCR ещё не проверены. Фото явно обозначено адаптацией.',
 2:'Размер проверяется по ffprobe и полному декоду; реальные Chromium/ffmpeg/OCR-пробы оставлены Claude.',
 3:'25/30/35/40/41 явно поддержаны контрактом и композитором; живой декод всех длительностей не запускался.',
 4:'Постоянный слой и строгий OCR первого/среднего/последнего и дополнительных кадров реализованы; живые кадры не проверены.',
 5:'DOM 1080/360, границы строк и минимум шрифта реализованы; реальный Chromium ещё не запускался.',
 6:'Оба положения и ограничения зон работают; unverified_platform_zones, актуальные интерфейсы без сети не проверены.',
 7:'Четыре разных оформления, проверенные локальные шрифты и пиксельный контраст реализованы; живой растр/QA ожидают Claude.',
 10:'Контекст реально влияет на бриф и продуктовые ворота; смысловая точность персоны, момента и нового убеждения проверяется человеком.',
 11:'Совместный линтер и именованное ревью работают; автоматическая проверка не доказывает естественность.',
 13:'Расчёт words/reading_wps из пресета; чтение конкретного текста на телефоне и естественная скорость требуют просмотра.',
 14:'Графемы и пиксельный детектор пропажи работают; проверенного emoji-шрифта нет, эмодзи по умолчанию запрещены.',
 16:'Схема A удержана до подтверждённой истории и датированного решения Max; метка не доказывает момент осознания.',
 17:'Схема B удержана до подтверждённой истории и решения Max; BAB не подменяет схему и смысловое ревью.',
 18:'C разрешена через draft/review/Max approve; реальная естественность обращения требует просмотра, одного you недостаточно.',
 19:'D разрешена, детектор первого лица вне цитат и линтер работают; смысл переосмысления проверяет именованный ревьюер.',
 20:'Схема E удержана до подтверждённой истории и решения Max; эмоциональный тон не доказывает смену самоощущения.',
 21:'Пак до пяти самостоятельных текстов работает; полный комплект A–E недоступен без отдельных решений Max.',
 22:'Входные хэштеги и лишние OCR-слова блокируются; итоговые живые кадры пока не проверены.',
 23:'Отдельный cta_mode=none и SHA-концовки реализованы, soft_endings пуст; живой ролик без скрытого CTA ещё не просмотрен.',
 26:'Есть два эксперимента L10; retention/read completion not_measured, рекламных сопоставимых результатов нет, вывод не сделан.',
}
# Production function and assertion are checked by lesson_evidence, not a prose claim.
EVIDENCE={
 1:('wall_text_broll.resolve',"self.assertEqual(got['kind'], 'video')","got['kind']"),
 2:('wall_text_qa.technical','self.assertEqual(got, [])','got'),
 3:('wall_text.pack',"self.assertEqual(got['specs'][0]['canvas']['duration_s'], duration)","got['specs'][0]['canvas']['duration_s']"),
 4:('wall_text_qa.sample_times',"self.assertEqual(times[-1], s['canvas']['duration_s']-1/s['canvas']['fps'])","times[-1]"),
 5:('wall_text_render.layout_issues','self.assertEqual(got, [])','got'),
 6:('wall_text_render.layout_issues','self.assertEqual(got, [])','got'),
 7:('wall_text_render.html_document',"self.assertIn('@font-face', got)",'got'),
 8:('wall_text.pack',"self.assertEqual(got['specs'][0]['background'], got['specs'][1]['background'])","got['specs'][0]['background']"),
 9:('wall_text.interview',"self.assertEqual(got['question']['field'], 'product')","got['question']['field']"),
 10:('wall_text.brief',"self.assertEqual(got['answers']['tone'], self.a['tone'])","got['answers']['tone']"),
 11:('wall_text.validate_paragraph',"self.assertEqual(got['semantic_status'], 'requires_named_review')","got['semantic_status']"),
 12:('wall_text.validate_paragraph',"self.assertEqual(got['text_sha256'], W.text_sha(text))","got['text_sha256']"),
 13:('wall_text.validate_paragraph',"self.assertEqual(got['reading_s'], len(text.split())/p['reading_wps'])","got['reading_s']"),
 14:('wall_text.emoji_spans','self.assertEqual(len(got), 4)','got'),
 15:('wall_text.paragraph',"self.assertEqual(W.paragraph(got['id'],self.root)['text'], TEXT)","W.paragraph(got['id'],self.root)['text']"),
 16:('wall_text.validate_paragraph',"self.assertEqual(got['pattern'], 'A')","got['pattern']"),
 17:('wall_text.validate_paragraph',"self.assertEqual(got['pattern'], 'B')","got['pattern']"),
 18:('wall_text.validate_paragraph',"self.assertEqual(got['semantic_status'], 'requires_named_review')","got['semantic_status']"),
 19:('wall_text.validate_paragraph',"self.assertEqual(got['pattern'], 'D')","got['pattern']"),
 20:('wall_text.validate_paragraph',"self.assertEqual(got['pattern'], 'E')","got['pattern']"),
 21:('wall_text.pack',"self.assertEqual(len(got['specs']), 5)","got['specs']"),
 22:('wall_text_qa.text_issues','self.assertEqual(got, [])','got'),
 23:('wall_text.draft',"self.assertEqual(got['text'], TEXT+' '+ending)","got['text']"),
 24:('wall_text.review',"self.assertFalse(got['use'])","got['use']"),
 25:('wall_text.save_pack',"self.assertEqual(got['specs'][0]['font_px'],52)","got['specs'][0]['font_px']"),
 26:('lesson_hypothesis.plan',"self.assertEqual(got['variants'], ['wall_text','character_text'])","got['variants']"),
}


def rows():
    result=[]
    review=(ROOT/'REVIEW-52-r1.md').read_text(encoding='utf-8')
    for line in review.splitlines():
        m=re.match(r'\| L10\.(\d+) \| (.*?) \| `urok-10/lesson.md:(\d+)`',line)
        if m:
            result.append(dict(id='L10.'+m[1],title_ru=m[2],source=SOURCE+':'+m[3],status='missing',default_in_mass=False,
                               implementation=dict(commands=[],presets=[],tests=[])))
    if {r['id'] for r in result}!={f'L10.{n}' for n in range(1,33)} or len(result)!=32:
        raise ValueError('accepted review must have exactly L10.1–L10.32')
    source=(ROOT/SOURCE).read_text(encoding='utf-8').splitlines()
    for r in result:
        if not source[int(r['source'].rsplit(':',1)[1])-1].strip():
            raise ValueError('empty lesson source line: '+r['id'])
    return result


def mark(data):
    from lesson_evidence import check
    tree=ast.parse((ROOT/'tests/test_wall_text.py').read_text(encoding='utf-8'))
    methods={int(m[1]):n.name for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)
             for m in [re.match(r'test_l10_(\d+)_',n.name)] if m}
    have={r['id']:r for r in data['items']}
    for baseline in rows():
        if baseline['id'] not in have:
            data['items'].append(baseline);have[baseline['id']]=baseline
    for baseline in rows():
        r=have[baseline['id']];n=int(r['id'].split('.')[1])
        r.update(source=baseline['source'],title_ru=baseline['title_ru'],default_in_mass=False)
        if n>26:
            if r.get('status') == 'missing' and not r.get('evidence'):
                r['decision']='B-roll implementation belongs to wave 53; run seed_lessons53 after this migration.'
            continue
        fn,assertion,observes=EVIDENCE[n]
        test=TEST+methods[n]
        e=dict(test=test,function=fn,assertion=assertion,observes=observes,requirement=r['title_ru'])
        r.update(status='implemented' if n in IMPLEMENTED else 'partial',evidence=[e],
                 implementation=dict(commands=['factory.py wall-text list'],presets=['presets/wall_text.json'],tests=[test],functions=[fn]))
        if n in IMPLEMENTED:r.pop('decision',None)
        else:r['decision']=PARTIAL[n]
        errors=check(r)
        if errors:raise ValueError(r['id']+': '+str(errors))
    return data


def main():
    from core import write_json
    import lessons
    data=json.loads(REGISTRY.read_text(encoding='utf-8'))
    before=lessons.coverage(data['items'])
    # Persist inventory before promotion: an interrupted run leaves honest gaps.
    existing={r['id'] for r in data['items']}
    data['items'].extend(r for r in rows() if r['id'] not in existing)
    write_json(REGISTRY,data)
    data=mark(data)
    errors=lessons.validate(data['items'])
    if errors:raise ValueError(errors)
    write_json(REGISTRY,data)
    print(json.dumps(dict(before=before,after=lessons.coverage(data['items']),L10=lessons.coverage(data['items'],10)),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
