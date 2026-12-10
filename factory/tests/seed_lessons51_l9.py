"""Idempotent lesson-9 evidence. Does not promote live model quality or touch L8."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'presets/lessons.json'
TEST='factory.tests.test_brief51_edit.Brief51Edit.'
# Every row has an observed production result and a negative scenario in the same test.
ROWS={
 1:('lineage_verdict_export_and_no_similar_generation',"self.assertEqual(it['source_sha256'],sha(self.path))","it['source_sha256']",None),
 2:('new_copy_snapshot_ocr_and_old_copy_refused',"self.assertEqual(it['copy']['hook'],self.hooks[1])","it['copy']['hook']",None),
 3:('selected_occurrences_preserve_other_words',"self.assertEqual(indexed['copy'],cp)","indexed['copy']",None),
 4:('localization_separate_approval_and_overflow',"self.assertEqual(it['copy'],cp)","it['copy']",'Отдельное language-bound copy_approval обязательно; нужен утверждённый перевод Max, установленный OCR-язык и проверка реального размещения.'),
 5:('generated_annotation_removed_not_style_ref',"self.assertEqual(self.result(bdir,it,self.changed(self.boxes['HEADLINE']))['status'],'PASS')","self.result(bdir,it,self.changed(self.boxes['HEADLINE']))['status']",None),
 6:('wardrobe_text_preserves_face_and_scene',"self.assertEqual(self.result(bdir,it,self.changed([30,55,40,25]))['status'],'UNVERIFIED')","self.result(bdir,it,self.changed([30,55,40,25]))['status']",'Три текстовых пресета одежды, защищённое лицо и фон; реализм одежды, тела/позы внутри delta требует живого просмотра.'),
 7:('multiple_garments_do_not_transfer_faces',"self.assertEqual(self.result(bdir,it,self.changed([30,55,40,25]))['status'],'UNVERIFIED')","self.result(bdir,it,self.changed([30,55,40,25]))['status']",'1–2 собственных garment refs в существующем лимите трёх приложений; выборочный перенос одежды проверяется на живой генерации.'),
 8:('specific_person_not_vary_person_or_competitor',"self.assertEqual(it['refs'][1]['sha256'],sha(file))","it['refs'][1]['sha256']",'Передаётся конкретный разрешённый синтетический герой. Фактическая идентичность, поза, свет и масштаб B требуют просмотра.'),
 9:('service_product_no_invented_packaging',"self.assertEqual(E.qa(bdir,self.state,self.ui_engine(it))['status'],'PASS')","E.qa(bdir,self.state,self.ui_engine(it))['status']",'Рабочая локальная адаптация продукта в экран сервиса. Физическая упаковка запрещена; нужны реальные одобренные UI-state/funnel факты Max.'),
 10:('exact_perspective_pixels_occlusion_and_ui_numbers',"self.assertEqual(E.qa(bdir,self.state,self.ui_engine(it))['status'],'PASS')","E.qa(bdir,self.state,self.ui_engine(it))['status']",'Гомография, точные пиксели, прямоугольные перекрытия и OCR работают. Реальный одобренный экран и читаемость в телефоне проверяются отдельно; произвольные маски перекрытия не подключены.'),
 11:('resize_rerenders_template_never_stretches',"self.assertEqual(q['status'],'PASS')","q['status']",'Перерисовка шаблона 1:1/4:5/9:16 с DOM/OCR работает через существующий рендер. В тесте rasterizer/OCR fake; живой Chromium не запускался. Landscape требует совместимого шаблона, генеративный resize имеет UNVERIFIED по protected regions.'),
 12:('upscale_is_resampling_not_recovered_details',"self.assertEqual(P.read(result['path']),P.resample(P.read(self.path),[200,200]))","P.read(result['path'])",'Локальный bilinear resampling проверен, новых деталей нет. Визуальное улучшение/восстановление деталей не доказано.'),
}

# Real ChatGPT edits, QA PASS, verdict approve by Max 29.10.2026 in the live factory (his words in verdicts.json).
LIVE_APPROVED={2:'out/AIF-20261028-001 AIF_115_v1_1x1: подзаголовок заменён, остальное точная копия исходника',
              3:'out/AIF-20261028-002 AIF_116_v1_9x16: одно слово в кнопке, остальное точная копия исходника',
              5:'out/AIF-20261028-003 AIF_117_v1_1x1: кнопка заменена по нарисованной рамке, рамка удалена'}


def mark(data):
    by={r['id']:r for r in data['items']}
    for number,(test,assertion,observes,reason) in ROWS.items():
        row=by[f'L9.{number}']
        function='static_edit.qa' if number in (9,10,11) else 'static_edit.execute' if number==12 else 'static_edit.plan'
        evidence=dict(test=TEST+f'test_l9_{number}_'+test,function=function,assertion=assertion,observes=observes,requirement=row['title_ru'])
        row.update(status='partial' if reason else 'implemented',default_in_mass=False,evidence=[evidence],
                   implementation=dict(commands=['factory.py edit plan --from AIF_001_v1_1x1 --file edit.json'],
                                       presets=[],tests=[evidence['test']],functions=[function]))
        if reason:row['decision']=reason
        else:row.pop('decision',None)
        if number in LIVE_APPROVED:row['live_confirmed']=LIVE_APPROVED[number]
        live={10:'test_ui_textless_phone_real_pixels_and_ocr',
              11:'test_resize_c09_f13_4x5_and_9x16_real_chromium_ocr',
              12:'test_upscale_2160_all_blocks_real_ocr'}
        if number in live:
            extra=dict(test='factory.tests.test_brief51_edit_live.LiveEdit.'+live[number],function='static_edit.qa',
                       assertion="self.assertEqual(qa['status'],'PASS')",observes="qa['status']",
                       requirement='Настоящие Chromium/Windows OCR: '+row['title_ru']+'; запуск FACTORY_TEST_LIVE=1.')
            row['evidence'].append(extra)
            row['implementation']['tests'].append(extra['test'])
            if extra['function'] not in row['implementation']['functions']:row['implementation']['functions'].append(extra['function'])
            if number in (10,11):
                row['status']='implemented';row.pop('decision',None)
        if number==1:
            general=dict(test=TEST+'test_fix1_general_verdict_requires_human_and_binds_spec',function='factory.main',
                         assertion="self.assertEqual(F.main(argv+['--reviewer','max','--reason','Max viewed and approved B']),0)",
                         observes="F.main(argv+['--reviewer','max','--reason','Max viewed and approved B'])",
                         requirement='Общий verdict: только человек с evidence, собственные SHA B/spec; отзыв approve A блокирует экспорт.')
            row['evidence'].append(general)
            row['implementation']['tests'].append(general['test'])
            row['implementation']['functions'].append(general['function'])
    return data


def main():
    data=json.loads(REGISTRY.read_text(encoding='utf-8'))
    mark(data)
    REGISTRY.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    print('L9: 6 implemented, 6 partial; L8 unchanged; live tests require FACTORY_TEST_LIVE=1')


if __name__=='__main__':main()
