"""Only Fix-3 evidence metadata; never modifies the bank or marks human approval."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    file=ROOT/'presets/lessons.json';data=json.loads(file.read_text(encoding='utf-8'))
    rows={r['id']:r for r in data['items']}
    additions={
        'L0.21':('test_cta_provenance_preserves_semantics_but_never_approves_composition','lesson_research.primary_provenance',
                 "self.assertEqual(checked['status'],'bank_composition')","checked['status']",
                 'Единый copy_bank включает все штатные CTA AWARENESS. H003 + benefit + CTA сохраняют происхождение и semantic credible, согласование композиции отдельно.'),
        'L2.13':('test_all_snapshot_tts_speech_is_checked_on_the_wire','provider_request.validate',
                 'self.assertEqual(len(proof),64)','proof',
                 'Общая финальная проверка actual argv для всех TTS снимка; params/media, JSON и вложенные @file проходят одинаковые copy/identity/schema/hash ворота. Неутверждённая речь и lesson/competitor voice по SHA не достигают create.'),
        'SD.9':('test_reviewed_compiled_video_reaches_one_checked_create','hf_cli.submit_batch',
                "self.assertEqual(result['submitted'],[0])","result['submitted']",
                'Роли исходных API-полей сохраняются: end_image не является начальным кадром. Проверенный start_image и exact request review проходят реальный submit к fake create; итоговые argv совпадают, мутации и неизвестные поля отклоняются.'),
        'L4.18':('test_canonical_force_preserves_proven_through_qc_video_and_plan','physical_hook.qc',
                 "self.assertEqual(result['status'],'PASS')","result['status']",
                 'Физика и PROVEN используют один canonical_vector. Downwards/vertically downwards/straight down сохраняют evidence через QC→video→plan; новая цель, отрицание, диагональ и изменение контакта не считаются эквивалентностью.'),
    }
    for iid,(method,fn,assertion,observes,note) in additions.items():
        row=rows[iid];row['review40r6_status']='partial';row['status']='implemented'
        row['decision']='40b Fix-3 после r6: '+note
        test='factory.tests.test_fix40b_r6.FinalBoundary.'+method
        for field,value in [('tests',test),('functions',fn)]:
            if value not in row['implementation'].setdefault(field,[]):row['implementation'][field].append(value)
        evidence=dict(test=test,function=fn,assertion=assertion,observes=observes,requirement=note)
        if evidence not in row.setdefault('evidence',[]):row['evidence'].append(evidence)
    extra={
        'L2.13':['test_clone_params_path_list_json_and_nested_atfile_never_create','test_every_freeform_field_and_container_requires_exact_review',
                  'test_nested_file_change_during_quote_is_bound_before_send','test_transport_and_ast_guard_have_one_paid_create_site'],
        'L0.21':['test_raw_model_plan_has_no_unquoted_visible_text_escape_to_create','test_review_is_bound_to_actual_payload_and_does_not_approve_new_copy'],
        'SD.9':['test_end_frame_cannot_become_exact_start_input','test_actual_argv_extra_fields_and_schema_keys_fail_closed',
                'test_model_plan_hash_rejects_mutation_of_other_parameters','test_last_boundary_mutation_rolls_back_intent_and_money',
                'test_subscription_actual_prompt_file_cannot_bypass_boundary'],
    }
    for iid,methods in extra.items():
        for method in methods:
            test='factory.tests.test_fix40b_r6.FinalBoundary.'+method
            if test not in rows[iid]['implementation']['tests']:rows[iid]['implementation']['tests'].append(test)
    file.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')


if __name__=='__main__':main()
