"""Idempotent L8B evidence update; L9 belongs to another isolated executor."""
import ast
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__': sys.path[:0]=[str(ROOT.parent),str(ROOT)]
REGISTRY=ROOT/'presets/lessons.json'
PREFIX='factory.tests.test_brief51_ugc_b.Brief51UGCB.'
ROWS=[
 (19,'ugc_images.coordinate',"self.assertIn('hero-quick',result['assets'])","result['assets']",'Реальные персонажи и их визуальное качество требуют просмотра и решения человека.'),
 (20,'ugc_images.qa_asset',"self.assertEqual(len(result['panels']),6)","len(result['panels'])",'Шесть панелей, PNG, OCR и enum-QA работают; реальная генерация идентичности не проверена.'),
 (21,'ugc_images.derive',"self.assertEqual(Path(result['file']).read_bytes(),PX.crop_bytes(a['hero-board']['file'],result['lineage']['box']))","Path(result['file']).read_bytes()",None),
 (22,'ugc_images.plan',"self.assertEqual(result['assignments']['2']['character'],'alex-face')","result['assignments']['2']['character']",'Отдельные доски и назначения работают; реальные разные личности требуют QA и одобрения.'),
 (23,'ugc_images.plan',"self.assertEqual(next(n for n in result['nodes'] if n['id']=='look2')['depends_on'],['hero-face'])","next(n for n in result['nodes'] if n['id']=='look2')['depends_on']",'Маршрут отдельных одобренных looks есть; реальные файлы одежды не генерировались.'),
 (24,'ugc_images.product_plan',"self.assertEqual(result['mode'],'UI')","result['mode']",None),
 (25,'ugc_images.physical_reference_plan',"self.assertTrue(result['nodes'][0]['qa']['six_views'])","result['nodes'][0]['qa']['six_views']",'У продукта нет физической версии; решение Max о decided_out требуется. Общий планировщик и QA-контракт не доказывают физический продукт PersProtect.'),
 (26,'ugc_images.physical_reference_plan',"self.assertEqual([(n['role'],n.get('panel')) for n in result['nodes'][1:]],[('PRODUCT HERO','hero'),('PRODUCT DETAIL','detail'),('PACKAGING',None)])","[(n['role'],n.get('panel')) for n in result['nodes'][1:]]",'У продукта нет физической версии; решение Max о decided_out требуется. Hero/detail/packaging остаются общим планом и QA-контрактом.'),
 (27,'ugc_images.qa_asset',"self.assertEqual(result['exact_text'],n['exact_text'])","result['exact_text']",'UI привязан к первому экрану, тексту и SHA; реальные UI-файлы и состояния утверждает Max.'),
 (28,'ugc_images.coordinate',"self.assertIn('hero-board',result['assets'])","result['assets']",'Права и синтетические приближения требуют конкретного решения человека; поля не доказывают права.'),
 (32,'ugc_images.qa_asset',"self.assertEqual(result['status'],'pass')","result['status']",'Отдельный профиль phone-UGC отвергает студию; реальные enum-наблюдения, анатомия и качество требуют просмотра.'),
 (33,'ugc_story.build_story',"self.assertEqual(parts[1]['state_in'],parts[0]['state_out'])","parts[1]['state_in']",'Поза, эмоция, руки, телефон и экран последовательно развиваются в плане; фактические переходы генератора требуют видео-QA.'),
 (34,'ugc_images.coordinate',"self.assertIn('hero-face',result['assets'])","result['assets']",'DAG, отзыв SHA и исполнитель gen связаны; доступность живого генератора и реальные изображения не подтверждены.'),
 (35,'ugc_images.coordinate',"self.assertEqual(result['status'],'awaiting_references')","result['status']",None),
 (36,'ugc_images.qa_asset',"self.assertEqual(result['status'],'pass')","result['status']",'Пиксели, геометрия, OCR и enum-факты проверяются; смысловые наблюдения о лице и руках требуют реального критика/человека.'),
 (44,'ugc_post.validate_voice',"self.assertEqual(result['duration'],1.)","result['duration']",'ElevenLabs speech-to-speech выполняется вне завода. Реальные однородность голоса и lip-sync требуют прослушивания/просмотра; локальный импорт проверяет слова, длительность и окна.'),
 (45,'ugc_post.import_stems',"self.assertEqual(result['rmse'],0.)","result['rmse']",'Demucs/разделитель вне завода; проверяются сумма stems и отсутствие слов по ASR, остаточную речь проверяет человек.'),
 (46,'ugc_post.translation_export',"self.assertEqual([r['id'] for r in result['fragments']],['P1'])","[r['id'] for r in result['fragments']]",'Перевод/дубляж HeyGen вне завода; экспорт ON CAMERA, импорт, длительности и порядок музыки проверены локально; перевод и губы утверждает Max.'),
 (47,'ugc_post.subtitles',"self.assertEqual(result['stage'],'subtitled')","result['stage']",'Финальная ASR, точный текст, vif_edit и OCR связаны; реальный ffmpeg/OCR прогон требует FACTORY_TEST_FFMPEG=1.'),
 (48,'ugc_examples.inventory',"self.assertEqual((len(result['items']),result['viewed']),(24,0))","(len(result['items']),result['viewed'])",'12 референсов, 7 изображений и 5 итоговых видео не скачаны и не просмотрены.'),
 (49,'lesson_hypothesis.plan',"self.assertEqual(result['variants'],['ugc_story','ugc_talking_presenter'])","result['variants']",'Гипотеза зарегистрирована; доверие, удержание и бизнес-результат not_measured без сопоставимых данных.'),
]
REVIEW={
 13:('ugc_refs.validate_existing','test_review6_q7_typed_images_only',"self.assertEqual(R.validate_existing(refs),refs)","R.validate_existing(refs)"),
 14:('ugc_timing.split_exact','test_review4_sentence_boundaries_abbreviation_ellipsis_and_same_delivery',"self.assertEqual(''.join(result),text)","''.join(result)"),
 29:('ugc_prompts.packages','test_review5_resolved_features_and_ignores_reach_prompt',"self.assertNotIn('canonical outfit',rows[0]['prompt'])","rows[0]['prompt']"),
 43:('ugc_story.package','test_review3_package_reuses_batch_and_unknown_journal',"self.assertEqual([r['batch'] for r in again['clips']],[r['batch'] for r in first['clips']])","[r['batch'] for r in again['clips']]")}


def mark(data):
    from factory.tests.seed_lessons51_l8a import mark as mark_a
    data=mark_a(deepcopy(data))
    tree=ast.parse((ROOT/'tests/test_brief51_ugc_b.py').read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Brief51UGCB')
    tests={int(n.name.split('_')[2]):n.name for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_l8_')}
    by={r['id']:r for r in data['items']}
    for num,function,assertion,observes,reason in ROWS:
        r=by[f'L8.{num}']; test=PREFIX+tests[num]
        r.update(status='partial' if reason else 'implemented',default_in_mass=False,
                 implementation=dict(commands=['vif.py ugc-story reference-plan --file story-card.json','vif.py ugc-story post-start --file assembly.json'],presets=['presets/ugc_story.json'],tests=[test],functions=[function]),
                 evidence=[dict(test=test,function=function,assertion=assertion,observes=observes,requirement=r['title_ru'])])
        if reason:r['decision']=reason
        else:r.pop('decision',None)
    for num,(function,method,assertion,observes) in REVIEW.items():
        r=by[f'L8.{num}']; test=PREFIX+method
        r['status']='implemented'; r.pop('decision',None)
        r['implementation']['tests'].append(test)
        if function not in r['implementation']['functions']:r['implementation']['functions'].append(function)
        r['evidence'].append(dict(test=test,function=function,assertion=assertion,observes=observes,requirement='REVIEW-51-r2: regression against the reproduced defect'))
        r['status_change']=dict(reason='REVIEW-51-r2 finding corrected; new behavioral regression covers the former overclaim.',review_test=test)
    by['L8.9']['decision']='Роли, enum-QA, OCR и реальные пиксели проверяются маршрутом части B; содержательный осмотр реальных изображений требует критика/человека.'
    by['L8.12']['decision']='Полный сценарий, I/my и коллективные выдуманные отзывы блокируются; консервативный фильтр не заменяет review смысла новой истории Max.'
    return data


def main():
    from lesson_evidence import check
    data=mark(json.loads(REGISTRY.read_text(encoding='utf-8-sig')))
    errors={r['id']:check(r) for r in data['items'] if r['id'].startswith('L8.')}
    errors={k:v for k,v in errors.items() if v}
    if errors:raise ValueError(errors)
    REGISTRY.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    print('updated 49 L8 rows with evidence; all L9 rows unchanged')


if __name__=='__main__':main()
