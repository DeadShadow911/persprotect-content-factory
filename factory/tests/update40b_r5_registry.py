"""Record r5 counterexample evidence; never claim an uncaptured preset executor."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    path=ROOT/'presets/lessons.json';data=json.loads(path.read_text(encoding='utf-8'))
    rows={r['id']:r for r in data['items']}
    additions={
        'L0.21':('test_meta_bank_composition_and_unapproved_suffix','lesson_research.semantic_assess',
                 "self.assertTrue(result['parts']['primary_text']['credible']['ok'])","result['parts']['primary_text']['credible']['ok']",
                 'Полный Meta primary text разбирается на банковские фрагменты с происхождением; семантический PASS сохраняется, новый неподтверждённый суффикс блокирует credible. Согласование композиции отдельно, copy_approved=false.'),
        'L2.13':('test_all_snapshot_speech_routes_and_unknown_audio','hf_cli.copy_gate',
                 'self.assertIsNone(hf_cli.copy_gate(batch,bdir))','hf_cli.copy_gate(batch,bdir)',
                 'Общая проверка prompt/dialogue для всех четырёх реальных TTS ID из снимка, включая text2speech_v2 и elevenlabs_v4. Unknown audio и лишние речевые поля закрыты до отправки. Контрпример r5 проверен через submit_batch с create=0.'),
        'SD.9':('test_final_boundary_rechecks_duration_ratio_and_audio_contract','hf_cli.copy_gate',
                'self.assertIsNone(hf_cli.copy_gate(planned,self.root))','hf_cli.copy_gate(planned,self.root)',
                'Реальные декодируемые медиа обязательны; JSON/повреждённый PNG не проходят. Duration/ratio и весь снимок API сверяются перед отправкой, включая фактические аргументы и смену batch во время quote.'),
        'L4.18':('test_empirical_equivalent_wording_survives_to_submit','physical_hook.qc',
                 "self.assertEqual(result['status'],'PASS')","result['status']",
                 'Ограниченная грамматика проверяет эквивалентность инвариантов механики. Vertically downward сохраняет исходные empirical/SHA через QC→video→plan→copy_gate; изменённые направление, контакт, камера или зона отзывают override.'),
    }
    for iid,(method,fn,assertion,observes,note) in additions.items():
        row=rows[iid];row['review40r5_status']='partial';row['status']='implemented'
        row['decision']='40b Fix-2 после r5: '+note
        test='factory.tests.test_fix40b_r5.FixR5.'+method
        for field,value in [('tests',test),('functions',fn)]:
            if value not in row['implementation'].setdefault(field,[]):row['implementation'][field].append(value)
        evidence=dict(test=test,function=fn,assertion=assertion,observes=observes,requirement=note)
        if evidence not in row.setdefault('evidence',[]):row['evidence'].append(evidence)
    extra={
        'L2.13':['test_real_text2speech_v2_rejected_through_submit','test_dialogue_has_no_promptless_escape','test_elevenlabs_dialogue_model_plan_and_submit'],
        'SD.9':['test_json_and_truncated_png_are_not_i2v_images','test_video_mutation_during_quote_cannot_reach_create','test_actual_sent_args_cannot_override_compiled_duration'],
        'L1.24':['test_canvas_states_missing_contracts_without_promoting_image_lesson'],
    }
    for iid,methods in extra.items():
        for method in methods:
            test='factory.tests.test_fix40b_r5.FixR5.'+method
            if test not in rows[iid]['implementation']['tests']:rows[iid]['implementation']['tests'].append(test)
    row=rows['L1.24'];row['review40r5_status']='partial';row['status']='partial'
    row['decision']='40b Fix-2: вход Canvas проверяется; get_cost/quote_required и job_id→file→sha256→human_verdict явно записаны как требования с transport_verified=false. В локальных снимках нет схемы get_cost для preset, ответа execute_preset, получения результата и пресета генератора изображений. Execution_blocker сохранён; формула за кадр только price_hint. Платное применение и L1.24 целиком не завершены.'
    path.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')


if __name__=='__main__':main()
