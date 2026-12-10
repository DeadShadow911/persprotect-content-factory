"""Fix-6: retain the r9 assessment and attach executable route evidence."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / 'presets/lessons.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    rows = {row['id']: row for row in data['items']}
    checks = [
        ('L0.20', 'test_exact_max_copy_approval_reaches_subscription', 'provider_request.static_prompt',
         'self.assertTrue(G.static_prompt(item))', 'G.static_prompt(item)',
         'Каждая строка проверяется до доверия snapshot; точное согласование Max сохраняет рабочую подписку.'),
        ('L0.20', 'test_model_plan_exact_copy_approval_and_review_reach_create', 'hf_cli.submit_batch',
         "self.assertEqual(result['submitted'], [0])", "result['submitted']",
         'Исходный model-plan с новым sub, точным copy_approval Max и request_review достигает fake create.'),
        ('L1.23', 'test_image_edit_style_cli_roles_reach_create_and_reject_identity', 'hf_cli.submit_batch',
         "self.assertEqual(result['submitted'], [0])", "result['submitted']",
         'Image-edit style-file сохраняет Image1 identity / Image2 style и проходит до fake create; lesson/competitor identity отклоняется.'),
        ('L4.6', 'test_all_physical_keyframe_models_and_mechanisms_reach_create', 'hf_cli.submit_batch',
         "self.assertEqual(result['submitted'], [0])", "result['submitted']",
         'Все шесть GREEN-механизмов проходят исходную CLI keyframe для трёх платных моделей: 18 fake create с quote/go/ledger.'),
    ]
    for iid, method, fn, assertion, observes, note in checks:
        row = rows[iid]
        row.update(review40r9_status='partial', status='implemented', decision='40b Fix-6: ' + note)
        test = 'factory.tests.test_fix40b_r9.FixR9.' + method
        for key, value in [('tests', test), ('functions', fn)]:
            if value not in row['implementation'][key]:row['implementation'][key].append(value)
        evidence = dict(test=test, function=fn, assertion=assertion, observes=observes, requirement=note)
        if evidence not in row['evidence']:row['evidence'].append(evidence)
    for iid, method in [
        ('L0.20', 'test_matching_unapproved_copies_block_direct_and_full_subscription'),
        ('L0.20', 'test_formula_pack_copy_is_recompiled_from_presets'),
        ('L0.20', 'test_copy_approval_is_exact_at_planning_and_final_gate'),
        ('L4.6', 'test_physical_extraction_stays_within_sections_and_contract_rejects_free_prose'),
    ]:
        test = 'factory.tests.test_fix40b_r9.FixR9.' + method
        if test not in rows[iid]['implementation']['tests']:rows[iid]['implementation']['tests'].append(test)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':main()
