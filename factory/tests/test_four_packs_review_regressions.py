"""Read-only planner regressions for independent review blockers."""
import unittest
from factory.tests.test_studio import StudioBase


class StaticScope(StudioBase):
    def memory_ctx(self, cid, media):
        import studio as S
        from prompt_builder import load_presets
        c = next(c for c in load_presets()['concepts'] if c['id'] == cid)
        from factory.tests.test_studio_four_static_packs import FourStaticPacks
        values = c.get('casting_presets') or c['hook_ids']
        oid = FourStaticPacks.authored_order(self, cid, values)
        order = self.order(oid)
        order['media'] = media
        if media == 'animated':
            for key, value in dict(zoom_profile='breathe', duration=15, music='none').items():
                order['answers'][key] = dict(value=value, by='user')
        return S.Ctx(order, self.out, self.state, self.orders)

    def test_new_static_contracts_refuse_nonstatic_at_common_gate(self):
        import studio as S
        for cid in ('C24', 'C25', 'C26'):
            for media in ('animated', 'video'):
                with self.subTest(concept=cid, media=media):
                    ctx = self.memory_ctx(cid, media)
                    with self.assertRaises(S.Refusal):
                        S.basis_candidates(ctx, 'concept:' + cid)
                    with self.assertRaises(S.Refusal):
                        S.build_card(ctx)

    def test_static_frozen_motion_matches_top_level_for_all_four_contracts(self):
        import studio as S
        for cid in ('C23', 'C24', 'C25', 'C26'):
            with self.subTest(concept=cid):
                card = S.build_card(self.memory_ctx(cid, 'static'))
                self.assertTrue(card['ok'], card['checks'])
                self.assertIsNone(card.get('motion'))
                self.assertIsNone(card['frozen']['motion'])
                self.assertEqual(card['frozen']['target_size'], [1080, 1920])

    def test_historical_c23_animated_motion_and_license_guard_remain(self):
        import studio as S
        ctx = self.memory_ctx('C23', 'animated')
        self.assertEqual(S.basis_candidates(ctx, 'concept:C23')[0], ['C23'])
        card = S.build_card(ctx)
        self.assertFalse(card['ok'])
        self.assertTrue(any('Beautiful Dream: exact source SHA256' in check for check in card['checks']))
        expected = dict(profile='breathe', amount_percent=5, duration_s=15, music='none')
        self.assertEqual(card['frozen']['motion'], expected)
        self.assertEqual({k: card['motion'][k] for k in expected}, expected)
        self.assertEqual(card['frozen']['target_size'], [1080, 1920])
        self.assertEqual(card['motion']['music_requirement'], ctx.concepts['C23']['music_requirement'])


class EditorialSweep(unittest.TestCase):
    def items(self):
        import concepts as C
        from prompt_builder import load_presets
        from factory import factory as F
        p = load_presets()
        c = next(c for c in p['concepts'] if c['id'] == 'C26')
        slots = C.concept_slots(p, c, 4, 'hook', ['9:16'], {})
        return p, F.plan_items(p, slots, 1, 'AIF', False, model_override='chatgpt', awareness=c['awareness'])

    def test_direct_editorial_hook_sweep_preserves_bank_awareness(self):
        import concepts as C
        p, items = self.items()
        self.assertEqual([(i['hook_id'], i['copy']['awareness'], i['effective_snapshot']['awareness']) for i in items],
                         [('H090', 'PA', 'PA'), ('H150', 'PrA', 'PrA'), ('H074', 'UA', 'UA'), ('H092', 'UA', 'UA')])
        for item in items:
            self.assertEqual(C.conflict_flags(p, item), [])

    def test_editorial_audit_rejects_copy_awareness_mutation(self):
        import copy
        import concepts as C
        p, items = self.items()
        for target in ('item', 'snapshot', 'both'):
            with self.subTest(target=target):
                item = copy.deepcopy(items[1])
                if target in ('item', 'both'):
                    item['copy']['awareness'] = 'PA'
                if target in ('snapshot', 'both'):
                    item['effective_snapshot']['copy']['awareness'] = 'PA'
                self.assertIn('effective_snapshot_truth', C.conflict_flags(p, item))
