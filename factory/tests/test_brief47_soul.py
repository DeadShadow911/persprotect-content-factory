"""Wave 47: L1.24 — ready style presets of image generators (Higgsfield Soul 2.0 styles), captured read-only. Offline: plans only."""
from pathlib import Path

from factory.tests.test_brief38 import Base
from core import read_json
import soul_styles as S


class Brief47Soul(Base):
    def test_image_style_plan_binds_the_captured_style_and_needs_quote_and_review(self):
        'L1.24'
        cat = S.catalogue()
        self.assertEqual(len(cat['styles']), 33)
        self.assertIn('style_id', [p['name'] for p in cat['schema']['parameters']])
        plan = S.image_plan(dict(style='Old smartphone', persona='woman_55', angle='spam_calls', ratio='9:16'), self.out, self.state)
        item = read_json(Path(plan['path']))['items'][0]
        self.assertEqual(item['params']['style_id'], S.style('Old smartphone')['id'])
        self.assertEqual((plan['planning_status'], plan['request_review_required']), ('quote_required', True))
        from lesson_models import visible_strings
        self.assertEqual(visible_strings(item['prompt']), [])                        # a text-free plate; copy goes on locally
        self.assertIn('Medicare', item['prompt'])                                     # dossier prose kept, quotation marks dropped
        import provider_request as G
        from hf_cli import ArgError
        payload = G.expand(G.planned_payload(item, read_json(Path(plan['path'])), Path(plan['path']).parent))
        with self.assertRaises(ArgError):
            G.check_text(item['model'], payload, item)                                 # no send without Max's exact request review

    def test_image_style_refuses_ratios_outside_schema_and_inventory_unknown_styles_and_references(self):
        'L1.24'
        base = dict(style='Old smartphone', persona='woman_55', angle='spam_calls')
        for bad in (dict(base, ratio='4:5'), dict(base, ratio='16:9'), dict(base, style='Totally new style'), dict(base, references=['a.png'])):
            with self.assertRaises(ValueError):
                S.image_plan(bad, self.out, self.state)
        from prompt_builder import load_presets
        for persona in load_presets()['personas']:                                    # every persona plans: staging prose never reads as copy
            S.image_plan(dict(base, persona=persona, angle='scammers'), self.out, self.state)
        self.assertIn('money to a grandson in trouble,', S.plate_prompt(load_presets(), 'grandma_74', 'scammers'))   # words kept, quotes dropped
        art = S.image_plan(dict(base, style='80s horror', ratio='1:1'), self.out, self.state)
        self.assertFalse(art['ad_suitable'])
