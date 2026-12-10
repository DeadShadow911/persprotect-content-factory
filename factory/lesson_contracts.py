"""Reviewed minimum observable contracts for the ten findings in REVIEW-39-r2.

The AST guard still traces calls/results. These contracts additionally prevent
replacing a reviewed behavioral assertion with the former name/presence checks.
They are local workflow coverage, not proof of real generator quality.
"""

def contract(method, function, assertion, observes, requirement):
    return dict(test='factory.tests.test_fix39_r2.Fix2.'+method, function=function,
                assertion=assertion, observes=observes, requirement=requirement)


FIX2 = {
 'L1.19': [contract('test_persona_reference_reaches_pack_and_preserves_face','pack.plan_pack',
    "self.assertEqual([(r['id'], r['role'], r['sha256']) for r in item['refs']], [(ref['id'], 'identity', ref['sha256'])])",
    "item['refs']", 'The plan attaches the approved identity file and its exact SHA.'),
    contract('test_persona_reference_reaches_pack_and_preserves_face','pack.plan_pack',
    "self.assertIn('keep this exact person identical (face', item['prompt'])", "item['prompt']", 'The generation prompt preserves the referenced face.'),
    contract('test_explore_layout_keeps_persona_identity','explore.plan',
    "self.assertTrue(all({r['role'] for r in item['refs']} == {'layout','identity'} for item in paired))", 'paired', 'Explore layout selection preserves the persona identity attachment.')],
 'L1.20': [contract('test_model_routing_task_to_model','lessons_static.advice',
    "self.assertEqual((result['task'], result['model']), (task, route['model']))", "result['model']", 'All routing table tasks select the specified model.'),
    contract('test_model_tasks_reach_explore_and_cli','explore.plan',
    "self.assertTrue(all(i['model_advice']['task'] == task for i in result['items']))", "result['items']", 'Explicit model tasks reach the real explore plan and CLI.')],
 'L1.25': [contract('test_image_edit_fetch_approve_edit_chain','hf_cli.fetch_batch',
    "self.assertEqual(batch['items'][0]['edit_depth'], depth)", "batch['items']", 'Fetched first and second edits enter the ordinary static allocator/registry.'),
    contract('test_image_edit_fetch_approve_edit_chain','lesson_models.image_edit',
    "self.assertEqual(plan['items'][0]['bound_media'][0]['sha256'], previous_sha)", "plan['items']", 'The second edit binds pixels of the actual first result after its own approval.')],
 'L3.4': [contract('test_grid_diversity_compares_tile_content','lessons_grids.check_set',
    "self.assertTrue(any('content' in e for e in G.check_set(rows, p)))", 'G.check_set(rows, p)', 'Duplicate tile content is refused despite distinct labels/styles and reordered tiles.')],
 'L4.3': [contract('test_hook_quantity_and_shortage_are_honest','physical_hook.start',
    "self.assertEqual(len(result['hooks']), min(10, len(P.bank(angle))))", "result['hooks']", 'Return up to ten eligible bank hooks across all angles, with honest shortages.'),
    contract('test_hook_quantity_and_shortage_are_honest','physical_hook.hook_scores',
    "self.assertFalse(P.hook_scores('spam_calls', 'Your privacy matters online today')['physical'])", "P.hook_scores('spam_calls', 'Your privacy matters online today')['physical']", 'Abstract relevance alone does not imply a physical mechanism.')],
 'L4.4': [contract('test_each_system_carries_its_own_complete_assessment','physical_hook.start',
    "self.assertIn(system['grade'], ('GREEN','YELLOW','RED'))", "system['grade']", 'Each offered system has its own causal grade.'),
    contract('test_each_system_carries_its_own_complete_assessment','physical_hook.start',
    "self.assertIn('intact', system['pre_action'])", "system['pre_action']", 'Each offered system has an intact pre-action state.')],
 'L4.5': [contract('test_each_system_carries_its_own_complete_assessment','physical_hook.lock',
    "self.assertEqual(card['text_method'], system['text_method'])", "card['text_method']", 'Lock preserves the selected material-specific text method.'),
    contract('test_each_system_carries_its_own_complete_assessment','physical_hook.lock',
    "self.assertEqual(card['protected_zone'], system['protected_zone'])", "card['protected_zone']", 'Lock preserves the selected protected text geometry.')],
 'L4.10': [contract('test_causality_and_ad_first_fail_on_counterexamples','physical_hook.grade',
    "self.assertFalse(P.grade(bad)['ad_first'], changes)", "P.grade(bad)['ad_first']", 'Ad-first depends on actual object, material and metaphor, not the bank hook alone.')],
 'L4.17': [contract('test_causality_and_ad_first_fail_on_counterexamples','physical_hook.grade',
    "self.assertEqual(P.grade(bad)['grade'], 'RED', changes)", "P.grade(bad)['grade']", 'Multiple contacts, absent/opposite force and incompatible material responses fail.')],
 'SD.7': [contract('test_revision_preserves_before_changing','physical_hook.revise',
    "self.assertLess(result['prompt'].index('Preserve exact text, lighting'), result['prompt'].index('Fix only contact slips'))", "result['prompt']", 'Preservation instructions precede changes.')],
}
