"""Apply reviewed Fix-1 evidence. Does not invent a completed Canvas executor."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    path=ROOT/'presets/lessons.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    rows={r['id']:r for r in data['items']}
    additions={
        'L0.21': [('test_meta_107_char_18_word_opening_keeps_semantic_pass','lesson_research.semantic_assess',
            "self.assertTrue(result['parts']['primary_text']['concise']['ok'])","result['parts']['primary_text']['concise']['ok']")],
        'L2.13': [('test_enhance_marks_delivery_without_changing_spoken_words','lesson_voice.voice_plan',
            "self.assertIn(delivery['instruction'], result['items'][0]['params']['instruction'])","result['items'][0]['params']['instruction']"),
            ('test_all_tts_prompt_is_spoken_copy_at_plan_and_send','hf_cli.copy_gate',
             "self.assertIsNone(hf_cli.copy_gate(valid, Path(valid['path']).parent))","hf_cli.copy_gate(valid, Path(valid['path']).parent)"),
            ('test_clone_origin_checks_path_hash_and_submit','hf_cli.copy_gate',
             "self.assertIsNone(hf_cli.copy_gate(valid, self.root))","hf_cli.copy_gate(valid, self.root)")],
        'SD.9': [('test_references_cover_exact_assets_and_i2v_needs_image','lesson_models.plan',
            "self.assertTrue(result['items'][0]['preflight']['ok'])","result['items'][0]['preflight']['ok']")],
        'L4.18': [('test_empirical_survives_unchanged_qc_and_video_but_revokes_changes','physical_hook.qc',
            "self.assertEqual(result['status'], 'PASS')","result['status']"),
            ('test_empirical_survives_unchanged_qc_and_video_but_revokes_changes','physical_hook.video_spec',
             "self.assertEqual(request['physical_card']['empirical'], card['empirical'])","request['physical_card']['empirical']")],
        'CALL.5': [('test_explore_grid_critic_receives_own_lesson_and_pixel_defect','lessons_static.critic',
            "self.assertFalse(grid['lesson_checks']['L3.9'])","grid['lesson_checks']['L3.9']")],
    }
    notes={
        'L0.21':'Meta primary text оценивается отдельно по открытию 125 символов; эвристика hook<=15 слов не отменяет semantic PASS; причина отказа согласована с флагом.',
        'L2.13':'Полный TTS prompt и утверждённый сценарий повторно проверяются перед отправкой; clone-origin проверяется по пути/хешу/own identity; Enhance передаёт эмоциональные и звуковые указания через instruction Qwen. Denoise отдельно.',
        'SD.9':'Роли покрывают ровно реальные медиа, I2V требует изображения; проверки повторяются на отправке. Без media standalone preflight неполный.',
        'L4.18':'Empirical сохраняется через QC→video при неизменных механике и инвариантах; реальные изменения отзывают override.',
        'CALL.5':'Explore назначает критерии по формату; обычный info_grid→critic проверяет собственные требования урока 3 и связывает дефект с ними.',
    }
    for iid,entries in additions.items():
        row=rows[iid];row['status']='implemented';row['decision']='40b Fix-1 после r4: '+notes[iid]
        row['review40r4_status']='partial'
        for method,fn,assertion,observes in entries:
            test='factory.tests.test_fix40b.Fix40.'+method
            for field,value in [('tests',test),('functions',fn)]:
                if value not in row['implementation'].setdefault(field,[]):row['implementation'][field].append(value)
            evidence=dict(test=test,function=fn,assertion=assertion,observes=observes,requirement=notes[iid])
            if evidence not in row.setdefault('evidence',[]):row['evidence'].append(evidence)
    for method in ('test_tts_script_approval_is_rechecked_and_bank_order_is_exact',
                   'test_tts_paid_gates_unknown_quote_and_outcome_never_resend',
                   'test_tts_mutation_during_quote_stops_before_create'):
        test='factory.tests.test_fix40b.Fix40.'+method
        if test not in rows['L2.13']['implementation']['tests']:rows['L2.13']['implementation']['tests'].append(test)
    row=rows['L1.24'];row['status']='partial'
    row['decision']='40b Fix-1: собственная входная схема Canvas, видео-source/job/SHA, строгий config, quote_required реализованы. Другим ID нужен снимок схемы. В предоставленном факте отсутствуют контракты точной котировки, execution ID и результата; безопасное платное исполнение через go/ledger не подключено. Canvas также не подтверждает пресет изображения из исходного урока.'
    row['implementation']['functions']=['lesson_presets.plan','lesson_presets.validate_config','lesson_presets.video_source']
    for method in ('test_canvas_rejects_approved_png_and_missing_other_schema','test_canvas_schema_config_source_and_unverified_price'):
        test='factory.tests.test_fix40b.Fix40.'+method
        if test not in row['implementation']['tests']:row['implementation']['tests'].append(test)
    command='vif.py video-prompt --model seedance_2_0 --file presets/video/lesson_prompt.json --media-file references.json'
    if command not in rows['SD.9']['implementation']['commands']:rows['SD.9']['implementation']['commands'].append(command)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')


if __name__=='__main__':main()
