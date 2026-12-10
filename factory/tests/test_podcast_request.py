"""Урок 12: денежная граница подкаста проходит настоящие ворота завода и не пускает подмену. Ничего не отправляется."""
import copy
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import sys
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import podcast as P
import podcast_request as R
from lesson_models import digest, sha
from provider_request import check_text, planned_payload, expand


def png(path, width=64, height=112):
    raw = b''.join(b'\x00' + bytes([120, 90, 60]) * width for _ in range(height))
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
                          chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


LINES = [('A', 'Why do the spam calls never stop?', 'hook'),
         ('B', 'Because blocking never touches the lists. Your number may be on sites that sell it.', 'body'),
         ('A', 'Where do people start?', 'body'),
         ('B', 'With a free email check. About two minutes. No card.', 'cta')]


def brief(model='kling3_0', approved=True, lines=LINES, production='turns'):
    copy_ = dict(story=[t for _, t, _ in lines])
    return dict(format='podcast', setting='warm_studio', model=model, ratio='9:16', direction='SP', production=production,
                people=dict(A=dict(look='a man of about 58 with short gray hair and a navy sweater'),
                            B=dict(look='a woman of about 62 with short silver hair and glasses')),
                turns=[dict(speaker=s, text=t, role=r) for s, t, r in lines],
                copy_approval=dict(reviewer='max', evidence='слова Max в чате', copy=copy_, sha256=digest(copy_)) if approved else None)


class PodcastRequest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.assets = self.dir / 'assets.json'
        rows = {}
        for name in ('cam_A', 'cam_B'):
            file = self.dir / (name + '.png')
            png(file)
            value = sha(file)
            rows[name] = dict(file=str(file), sha256=value, origin='own:generated test', decision=dict(reviewer='max', verdict='approved', sha256=value, evidence='смотрел кадр'))
        self.assets.write_text(json.dumps(dict(assets=rows)), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def package(self, **kw):
        plan = P.build_plan(brief(**kw))
        return plan, R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')

    def test_turns_package_passes_gates_and_spends_nothing(self):
        plan, got = self.package()
        self.assertEqual(len(got['clips']), 4)
        self.assertFalse(got['automatic_spend'])
        batch = json.loads(Path(got['clips'][0]['batch']).read_text(encoding='utf-8'))
        self.assertEqual(batch['planning_status'], 'quote_required')
        self.assertTrue(batch['requires_amount_consent'])
        preview = json.loads(Path(got['clips'][1]['request_preview']).read_text(encoding='utf-8'))
        self.assertEqual(preview['spoken_text'], [LINES[1][1]])
        self.assertEqual(preview['visible_text'], [])
        self.assertIsNone(preview['reviewed_by'])

    def test_second_package_does_not_duplicate_a_batch(self):
        plan, first = self.package()
        second = R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')
        self.assertEqual([c['batch'] for c in first['clips']], [c['batch'] for c in second['clips']])

    def test_unapproved_script_cannot_be_packaged(self):
        plan = P.build_plan(brief(approved=False))
        self.assertEqual(plan['status'], 'awaiting_script_approval')
        with self.assertRaises(ValueError):
            R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')

    def test_lint_blocks_fact_about_viewer(self):
        lines = [('A', 'Why do the spam calls never stop?', 'hook'),
                 ('B', 'Your number is on sites that sell it.', 'body')]
        plan = P.build_plan(brief(lines=lines))
        self.assertTrue(R.lint_script(plan))
        with self.assertRaises(ValueError):
            R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')

    def test_free_in_a_body_line_is_refused_before_planning(self):
        lines = [('A', 'Why do the spam calls never stop?', 'hook'),
                 ('B', 'Run the free check right now.', 'body')]
        with self.assertRaises(ValueError):
            P.build_plan(brief(lines=lines))

    def test_changed_frame_refused(self):
        plan, _ = self.package()
        png(self.dir / 'cam_A.png', 80, 140)
        with self.assertRaises(ValueError):
            R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')

    def test_frame_without_a_human_look_refused(self):
        data = json.loads(self.assets.read_text(encoding='utf-8'))
        data['assets']['cam_A']['decision']['evidence'] = ''
        self.assets.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(ValueError):
            R.load_assets(self.assets)

    def test_foreign_origin_refused(self):
        data = json.loads(self.assets.read_text(encoding='utf-8'))
        data['assets']['cam_A']['origin'] = 'competitor:Guardio'
        self.assets.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(ValueError):
            R.load_assets(self.assets)

    def test_item_edit_is_caught(self):
        plan = P.build_plan(brief())
        assets = R.load_assets(self.assets)
        clip = plan['clips'][0]
        spec = R.request(plan, clip, assets, self.assets)
        self.assertEqual(R.validate_item(spec)['speech'], LINES[0][1])
        for key, value in (('prompt', spec['prompt'] + ' extra'), ('params', dict(spec['params'], duration=10)), ('media', {'start_image': [assets['assets']['cam_B']['file']]})):
            bad = copy.deepcopy(spec)
            bad[key] = value
            with self.assertRaises(ValueError):
                R.validate_item(bad)

    def test_wire_edit_is_caught(self):
        plan = P.build_plan(brief())
        assets = R.load_assets(self.assets)
        spec = R.request(plan, plan['clips'][0], assets, self.assets)
        wire = dict(spec['params'], prompt=spec['prompt'], **spec['media'])
        self.assertTrue(R.validate_item(spec, wire))
        with self.assertRaises(ValueError):
            R.validate_item(spec, dict(wire, prompt=wire['prompt'] + ' Say something else.'))

    def test_series_waits_for_the_previous_last_frame(self):
        data = json.loads(self.assets.read_text(encoding='utf-8'))
        data['assets']['master'] = dict(data['assets']['cam_A'])
        self.assets.write_text(json.dumps(data), encoding='utf-8')
        plan, got = self.package(production='series')
        statuses = [c['status'] for c in got['clips']]
        self.assertEqual(statuses[0], 'quote_required')
        self.assertTrue(all(s == 'waiting_previous_clip' for s in statuses[1:]) or len(statuses) == 1)

    def test_intone_has_no_paid_wire_yet(self):
        plan = P.build_plan(brief(model='intone'))
        with self.assertRaises(ValueError):
            R.package(plan, self.assets, self.dir / 'out', self.dir / 'state')


if __name__ == '__main__':
    unittest.main()
