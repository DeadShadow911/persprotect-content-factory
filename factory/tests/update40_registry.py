"""Explicit reviewed evidence additions for 40b; does not infer status from AST or test names."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PREFIX='factory.tests.test_brief40b.Brief40.'
# Only declared behavioral assertions below authorize a promotion in this migration.
ADDITIONS={
'SD.2':('video-prompt --model seedance_2_0 --file spec.json','video_prompts.build','test_timeline_every_action_positive_and_no_overlap',"self.assertTrue(all(r['end']>r['start'] for r in result['timeline']))","result['timeline']"),
'KL.8':('anim subtle --from AIF_001_v1_9x16','lesson_local.subtle','test_subtle_real_prompt_has_three_motions',"self.assertIn(phrase,prompt)",'prompt'),
'KL.4':('video-prompt --model kling3_0 --file spec.json','video_prompts.build','test_full_contract_and_preflight_missing_fields',"self.assertIn(spec[field],result['prompt'])","result['prompt']"),
'SD.9':('video-prompt --model seedance_2_0 --file spec.json','video_prompts.build','test_full_contract_and_preflight_missing_fields',"self.assertFalse(failed['preflight']['results'][field]['ok'])","failed['preflight']['results'][field]['ok']"),
'L4.3':('physical-hook start --angle spam_calls','physical_hook.start','test_filtered_physical_hooks_and_shortfall',"self.assertTrue(all(all(h['visual_scores'].values()) for h in result['hooks']))","result['hooks']"),
'L4.7':('physical-hook qc --file card.json --image frame.png','physical_hook.qc','test_actual_geometry_camera_and_equivalent_wording',"self.assertEqual(result['status'],'PASS')","result['status']"),
'L4.8':('physical-hook qc --file card.json --image frame.png','physical_hook.qc','test_actual_geometry_camera_and_equivalent_wording',"self.assertIn('one slow forward dolly',result['video_handoff']['prompt'])","result['video_handoff']['prompt']"),
'L4.18':('physical-hook keyframe --file card.json','physical_hook.grade','test_empirical_override_complexity_but_never_physics',"self.assertEqual(result['grade'],'GREEN')","result['grade']"),
'L3.4':('grids check-set --file grids.json','lessons_grids.check_set','test_grid_cosmetic_titles_cannot_hide_same_content',"self.assertTrue(any('content' in error for error in result))",'result'),
'L0.3':('plan --explore --n 4 --no-refs','explore.plan','test_persona_reasoning_reaches_prompt_with_source',"self.assertEqual(len(reason['benefit_chain']['so_what']),3)","reason['benefit_chain']['so_what']"),
'L0.5':('plan --explore --n 4 --no-refs','explore.plan','test_persona_reasoning_reaches_prompt_with_source',"self.assertEqual(reason['persona'],reason['transformation']['persona'])","reason['transformation']['persona']"),
'L0.21':('research quality --file copy.json','lesson_research.semantic_assess','test_quality_repetition_evidence_and_separate_meta',"self.assertEqual(set(result['parts']),{'creative','primary_text'})","result['parts']"),
'L0.14':('lesson-workflow short-plan --file plan.json','lesson_workflows.short_plan','test_short_bank_validation_and_real_plan_selection',"self.assertTrue(all(i['hook_id'] in {r['id'] for r in bank['rows']} for i in result['items']))","result['items']"),
'L0.16':('lesson-workflow advance --file decision.json','lesson_workflows.advance','test_experiment_requires_comparable_results_and_human_transition',"self.assertEqual(advanced['frozen']['hook'],'H001')","advanced['frozen']['hook']"),
'L2.4':('avatar select-speaker --file options.json --speaker 1','lesson_avatar.select_speaker','test_speaker_pause_choice_and_context_specific_profiles',"self.assertEqual(result['speakers'],[options['speakers'][1]])","result['speakers']"),
'L1.25':('image-edit --from AIF_001_v1_9x16 --model nano_banana_2 --instruction resize --target-ratio 16:9','lesson_models.image_edit','test_image_edit_ratio_fetch_and_next_source',"self.assertEqual(result['items'][0]['params']['aspect_ratio'],ratio)","result['items'][0]['params']['aspect_ratio']"),
'CALL.5':('critic --batch out/sample','lessons_static.critic','test_critic_detects_lesson_failure_despite_profile_match',"self.assertFalse(result[0]['lesson_checks']['L1.6'])","result[0]['lesson_checks']['L1.6']"),
'L2.13':('voice-design plan --file voice.json','lesson_voice.voice_plan','test_voice_design_ready_id_and_room_filter',"self.assertEqual(result['items'][0]['params']['voice_id'],'fixture-user-voice')","result['items'][0]['params']['voice_id']"),
'SD.6':('lesson-workflow video-collect --file experiment.json','lesson_workflows.collect_experiment','test_seedance_collect_binds_qc_to_each_result_and_revises_defect',"self.assertIn('reduce motion around headline',result['revision']['prompt'])","result['revision']['prompt']"),
'SD.8':('physical-hook reveal --ending AIF_001_v1_9x16 --regions regions.json','lesson_local.reveal_ending','test_reveal_render_command_timeline_and_pending_verdict',"self.assertEqual(result['items'][0]['timeline'][-1],dict(role='hold',start=1.2,end=3))","result['items'][0]['timeline']"),
'CALL.10':('physical-hook concat --video first.mp4 --video second.mp4 --ending AIF_001_v1_9x16','lesson_local.concat_parts','test_concat_preserves_speech_input_and_synthesizes_only_missing_audio',"self.assertEqual([r['path'] for r in result['items'][0]['inputs'][1:]],[str(c.resolve()) for c in clips])","result['items'][0]['inputs']"),
}


def main():
    path=ROOT/'presets/lessons.json';registry=json.loads(path.read_text(encoding='utf-8'))
    for row in registry['items']:
        iid=row['id']
        def command_name(command):
            if command.startswith(('video-prompt ','image-edit ','avatar ','physical-hook ')):return 'vif.py '+command
            return command.replace('anim subtle ','zoom subtle ')
        row['implementation']['commands']=list(dict.fromkeys(command_name(c) for c in row['implementation']['commands']))
        for e in row.get('evidence',[]):
            if iid=='L2.3' and "draft['brief']['speaker']"==e['observes']:e['assertion']="self.assertIn('neighbor',draft['brief']['speaker'])"
            if iid=='L2.4' and e['function']=='lesson_avatar.draft':e.update(assertion="self.assertEqual(len(options['speakers']),3)",observes="options['speakers']")
        if iid in ADDITIONS:
            command,function,method,assertion,observes=ADDITIONS[iid];test=PREFIX+method
            command=command_name(command)
            entry=dict(test=test,function=function,assertion=assertion,observes=observes,requirement=row['title_ru']+'; r3 counterexample, BRIEF-40b')
            impl=row['implementation']
            for key,value in [('commands',command),('functions',function),('tests',test)]:
                if value not in impl.setdefault(key,[]):impl[key].append(value)
            if entry not in row.setdefault('evidence',[]):row['evidence'].append(entry)
            row.update(status='implemented',decision='40b: локальный путь и тест r3; внешние генерации не выполнялись. Медиа-интеграции требуют ffmpeg.')
        if iid=='KL.9':row['decision']='HIGGSFIELD-FACTS-2026-10-08.json KL.9_cfg_guidance: ни одна указанная схема Kling Higgsfield не предоставляет cfg/guidance; decided_out.'
        if iid=='L1.24':
            row['decision']='40b: реальный get_presets snapshot и выбор реализованы; схема execute_preset/совместимость с generation model в предоставленном снимке отсутствует. Применение и интеграция с go/ledger заблокированы до получения схемы.'
            row['implementation']['commands'].extend(x for x in ['style-preset list','style-preset plan --file preset.json'] if x not in row['implementation']['commands'])
            if 'presets/higgsfield-presets-2026-10-08.json' not in row['implementation']['presets']:row['implementation']['presets'].append('presets/higgsfield-presets-2026-10-08.json')
    path.write_text(json.dumps(registry,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')


if __name__=='__main__':main()
