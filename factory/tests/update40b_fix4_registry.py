"""Fix-4 evidence only; no advertising approvals or bank changes."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    path=ROOT/'presets/lessons.json';data=json.loads(path.read_text(encoding='utf-8'))
    rows={r['id']:r for r in data['items']}
    specs={
        'L0.20':('FixR7','test_snapshot_free_directions_cannot_reach_subscription','provider_request.static_prompt',
                 'self.assertFalse(G.static_prompt(item))','G.static_prompt(item)',
                 'Свободные research_direction не наследуют доверие компилятора и не достигают подписочного транспорта; исходные поля восстанавливаются из досье/банков.'),
        'L1.25':('FixR7','test_image_edit_cli_review_reaches_create','hf_cli.submit_batch',
                 "self.assertEqual(result['submitted'],[0])","result['submitted']",
                 'Исходная CLI image-edit принимает точный request_review и проходит quote/go/ledger к fake create без правки batch.json.'),
        'L2.14':('VifR7','test_fetch_human_decision_next_wave_without_manual_media_writes','hf_cli.submit_batch',
                 "self.assertEqual(result['submitted'],[4,5])","result['submitted']",
                 'Safety: семь отправок, wait/fetch, явная команда review-media Max по SHA/job, затем два lipsync; без ручного media.json. Решение требуется в плане до первой оплаты.'),
        'L4.17':('FixR7','test_direction_target_cannot_hide_second_action_or_negation','physical_hook.grade',
                 "self.assertNotEqual(P.grade(bad)['grade'],'GREEN')","P.grade(bad)['grade']",
                 'Три контрпримера r7 не GREEN; поддельный положительный vision ответ не позволяет пройти QC и планирование видео.'),
        'CALL.7':('FixR7','test_physical_video_cli_review_reaches_create','hf_cli.submit_batch',
                  "self.assertEqual(result['submitted'],[0])","result['submitted']",
                  'Physical-hook video: карточка, PNG, положительный QC, review через исходную CLI, fake create после go и ledger.'),
        'CALL.8':('FixR7','test_revision_set_original_request_reviews_reach_three_creates','hf_cli.submit_batch',
                  "self.assertEqual([r['submitted'] for r in results],[[0],[0],[0]])",'results',
                  'Revision-set: три review через исходный JSON; видео/голос из fetch с явным review-media в исходной партии; три fake create без фиктивной ручной identity-записи.'),
    }
    for iid,(cls,method,fn,assertion,observes,note) in specs.items():
        row=rows[iid];row.update(review40r7_status='partial',status='implemented',decision='40b Fix-4: '+note)
        test=f'factory.tests.test_fix40b_r7.{cls}.{method}'
        for key,value in [('tests',test),('functions',fn)]:
            if value not in row['implementation'].setdefault(key,[]):row['implementation'][key].append(value)
        ev=dict(test=test,function=fn,assertion=assertion,observes=observes,requirement=note)
        if ev not in row['evidence']:row['evidence'].append(ev)
    for iid,method in [('CALL.7','test_zoom_subtle_cli_review_reaches_create'),('L0.20','test_other_snapshot_prose_does_not_inherit_compiler_trust'),
                       ('L0.20','test_style_role_cannot_hide_identity_instruction_even_with_review'),('L1.25','test_review_rejects_changed_instruction_media_and_roles')]:
        test='factory.tests.test_fix40b_r7.FixR7.'+method
        if test not in rows[iid]['implementation']['tests']:rows[iid]['implementation']['tests'].append(test)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')

if __name__=='__main__':main()
