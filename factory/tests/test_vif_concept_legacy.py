"""BRIEF-36 fixtures: disclosure omitted by default; paid stage generation unchanged."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vif_plan as P
import vif_recipes as R
from prompt_builder import load_presets

FIXTURES = {
    'ugc_talking_presenter': '5c176af67c943c8318f9809f0c67382037e86b075a37bfedcfb6a20fc3d871e2',
    'ugc_presenter_sandwich': '5ea2739578780b4600c95ef90dcd68eae2bf46756b513ea74d845f261bcc0e17',
    'faceless_voiced_montage': '83996f03e400836befb5209c9f904f4039355e55978e7d0a7dbc229beae2873b',
    'chat_sms_reenactment': '2dcbd939fdb49c643dfe4b78d0762f27d75b79b9403ca9932bdfcdde26dea10c',
    'text_motion_graphic': 'ae4eeb5595c6c8a86af2644a91b638d47823981f5032e51bbb9826aac930fb67',
    'living_static': 'e759feef943d196ff58dd95211c9ce3acd72dc39c362fd3eb26e80ce68e2a14c',
}

class LegacyBytes(unittest.TestCase):
    def test_pinned_outputs_and_paid_inputs(self):
        p, lib = load_presets(), R.load_recipes(research_file=None)
        for rid, expected in FIXTURES.items():
            with self.subTest(recipe=rid):
                spec = P.normalize_request({'outputs': [{'media': 'video', 'count': 2, 'recipe': rid}]}, lib, p)['outputs'][0]
                outputs = P.plan_video_outputs(spec, 0, lib, p, 1)
                stages = []
                for o in outputs:
                    stages += P.stage_jobs(lib, p, lib['recipes'][rid], o, len(stages))
                raw = json.dumps([outputs, stages], sort_keys=True, ensure_ascii=False).encode()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)
