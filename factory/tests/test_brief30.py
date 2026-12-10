"""BRIEF-30: exact-text stills (S1), UI templates A15/A16 + A02 `photo_scenario` + A04 `message` (S2),
draft concepts C13-C15 (S3).

Pure-logic tests: frozen art fixture, injected DOM measurement, fake PNG/OCR. They need no Chromium,
ffmpeg or Windows OCR (OCR retry variants are disabled where a fake engine is used).
`LiveStillTests` is ENVIRONMENT-LIMITED: real Chromium (Playwright) + Windows OCR; skipped elsewhere.
"""
import copy
import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import anim
import anim_art as A
import anim_compile as C
import anim_layout as Lay
import anim_qa as Q
import anim_still as S
import concepts as co
import prompt_builder as pb
import textcheck
from anim_compile import motion_value
from core import write_json
from factory import factory as F
from factory.tests.test_anim_render import synthetic_layout
from factory.tests.anim_fixture27 import fixture, install
from lint import lint_item

NEW = ('C13', 'C14', 'C15')


def write_png(path, w, h, color=(244, 246, 248)):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    raw = (b'\x00' + bytes(color) * w) * h
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))


def fake_layout(spec):
    layout = synthetic_layout(spec)
    for e in layout['elements']:
        e['lines'] = [dict(text=e['text'], bbox=list(e['line_boxes'][0]))]
    return layout


def settled(spec):
    return spec['canvas']['duration_s'] - 1 / spec['canvas']['fps']


def fake_still(color=(244, 246, 248), size=None):
    def render(spec, media):
        w, h = size or (spec['canvas']['width'], spec['canvas']['height'])
        write_png(media, w, h, color)
        t = settled(spec)
        layout = fake_layout(spec)
        return dict(layout=layout, final_elements=layout['elements'], settled_time_s=t,
                    camera=motion_value(spec['motion'], t, spec['canvas']['duration_s']))
    return render


def geometry_engine(specs, orphan=False):
    """Fake structured Windows OCR: every DOM role word read exactly at its line box."""
    by_id = {s['id']: s for s in specs}
    def engine(path):
        spec = by_id[Path(path).name.split('.')[0]]
        lines = []
        for region in Q.role_regions(spec, fake_layout(spec), settled(spec)):
            for line in region['lines']:
                x, y, w, h = line['bbox']; words = line['text'].split()
                lines.append(dict(text=line['text'], words=[dict(text=t, bbox=[x + i * w / len(words), y, w / len(words) * .9, h])
                                                            for i, t in enumerate(words)]))
        if orphan:
            lines.append(dict(text='Verified', words=[dict(text='Verified', bbox=[4.0, 4.0, 60.0, 20.0])]))
        return {'schema': 'windows.ocr-geometry/v1', 'lines': lines}
    return engine


class StillLifecycleTests(unittest.TestCase):
    """S1 gates, pure logic (fake PNG, fake structured OCR, no OCR retries)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.batch = anim.save_pack(anim.plan('C15', tid='A16', layout_variant='flat', ratio='4:5', size=3),
                                    Path(self.tmp.name) / 'out-anim')
        self.specs = anim.load_pack(self.batch, check_music=False)['specs']
        self.ids = [s['id'] for s in self.specs]
        self.no_retry = patch.object(textcheck, 'OCR_VARIANTS', ())
        self.no_retry.start()

    def tearDown(self):
        self.no_retry.stop()
        self.tmp.cleanup()

    def still(self, **kw):
        return S.still_batch(self.batch, rasterizer=fake_still(**{k: v for k, v in kw.items() if k in ('color', 'size')}),
                             engine=kw.get('engine', geometry_engine(self.specs)), only=kw.get('only'))

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = F.main(['anim', *args])
        return code, out.getvalue(), err.getvalue()

    def test_still_size_hash_and_four_checks_without_rights(self):
        qa = self.still()
        for spec in self.specs:
            media = self.batch / 'stills' / (spec['id'] + '.png')
            r = qa[spec['id']]
            self.assertEqual(r['status'], 'PASS', r)
            self.assertEqual(r['technical']['size'], [1080, 1350])
            self.assertEqual(r['media_sha256'], C.file_hash(media))
            self.assertEqual(r['spec_sha256'], S.still_key(spec))
            self.assertNotIn('rights', r)
            self.assertNotIn('audio', r)
            self.assertEqual(r['text']['comparator'], 'spatial-role-lines')
        self.assertEqual(C.read(self.batch / 'stills' / 'qa.json'), qa)
        # Video QA writing spec['qa'] never stales a still.
        spec = self.specs[0]
        self.assertEqual(S.still_key(spec), S.still_key(dict(spec, qa={'text': {'status': 'PASS'}})))

    def test_qa_statuses_conflict_unavailable_and_wrong_size(self):
        qa = self.still(engine=geometry_engine(self.specs, orphan=True))
        self.assertTrue(all(r['text']['status'] == 'UNVERIFIED' and r['status'] == 'UNVERIFIED' for r in qa.values()))
        qa = self.still(engine=lambda path: None)
        self.assertTrue(all(r['text']['status'] == 'UNVERIFIED' for r in qa.values()))
        qa = self.still(size=(1080, 1080))
        self.assertTrue(all(r['technical']['status'] == 'FAIL' and r['status'] == 'FAIL' for r in qa.values()))
        self.assertTrue(all('wrong canvas size' in r['technical']['issues'] for r in qa.values()))
        with self.assertRaisesRegex(C.Refusal, 'unknown_id'):
            self.still(only=['AIF_999_v1_4x5'])

    def test_export_gate_no_approve_fail_stale_and_agent(self):
        self.still()
        with self.assertRaisesRegex(C.Refusal, 'human_verdict_required'):
            S.export_stills(self.batch)                       # nothing approved
        iid = self.ids[0]
        for reviewer in ('Claude', 'codex', 'hermes-agent', '  '):
            with self.assertRaisesRegex(C.Refusal, 'human_verdict_required'):
                S.record_verdict(self.batch, iid, 'approve', reviewer)
        S.record_verdict(self.batch, iid, 'approve', 'max')
        S.record_verdict(self.batch, self.ids[1], 'reject', 'max', 'weak')
        dest = S.export_stills(self.batch)
        manifest = C.read(dest / 'manifest.json')
        self.assertEqual((manifest['credits'], manifest['media_type'], manifest['music']), (0, 'still', None))
        self.assertEqual([i['id'] for i in manifest['items']], [iid])
        self.assertEqual({s['id'] for s in manifest['skipped']}, set(self.ids[1:]))
        self.assertEqual(C.file_hash(dest / (iid + '.png')), manifest['items'][0]['media_sha256'])
        # A verdict file edited to name an agent is refused at export time too.
        path = self.batch / 'stills' / 'verdicts.json'
        data = C.read(path); good = copy.deepcopy(data)
        data[iid]['reviewer'] = 'Codex reviewer'; write_json(path, data)
        with self.assertRaisesRegex(C.Refusal, 'human_verdict_required'):
            S.export_stills(self.batch)
        write_json(path, good)
        # FAIL -> refused even with a human approve.
        self.still(size=(1080, 1080))
        S.record_verdict(self.batch, iid, 'approve', 'max')
        with self.assertRaisesRegex(C.Refusal, 'qa_export_gate'):
            S.export_stills(self.batch)

    def test_verdict_binding_rerender_invalidates_old_approve(self):
        self.still()
        iid = self.ids[0]
        code, out, _ = self.cli('verdict', '--batch', str(self.batch), '--id', iid, '--v', 'approve', '--still')
        self.assertEqual((code, out.strip()), (0, iid + ': approve'))
        verdict = C.read(self.batch / 'stills' / 'verdicts.json')[iid]
        self.assertEqual(verdict['media_sha256'], C.file_hash(self.batch / 'stills' / (iid + '.png')))
        self.assertFalse((self.batch / 'verdicts.json').exists())   # video verdicts untouched
        media = self.batch / 'stills' / (iid + '.png')
        media.write_bytes(media.read_bytes() + b'tamper')            # bytes changed after QA/approve
        with self.assertRaisesRegex(C.Refusal, 'qa_stale'):
            S.export_stills(self.batch)
        self.still(color=(250, 250, 250), only=[iid])                 # re-render: fresh QA, new hash
        self.assertEqual(C.read(self.batch / 'stills' / 'qa.json')[iid]['status'], 'PASS')
        with self.assertRaisesRegex(C.Refusal, 'human_verdict_required'):
            S.export_stills(self.batch)                               # old approve bound to old bytes
        S.record_verdict(self.batch, iid, 'approve', 'max')
        self.assertTrue((S.export_stills(self.batch) / (iid + '.png')).is_file())

    def test_album_lists_stills_and_cli_export(self):
        code, _, err = self.cli('album', '--batch', str(self.batch))
        self.assertEqual(code, 4); self.assertIn('missing_render', err)
        self.still()
        code, out, err = self.cli('album', '--batch', str(self.batch))
        self.assertEqual(code, 0, err)
        media = [l[6:] for l in out.splitlines() if l.startswith('MEDIA:')]
        self.assertEqual([Path(m).name for m in media], [i + '.png' for i in self.ids])
        self.assertTrue(all(Path(m).parent.name == 'stills' for m in media))
        self.assertIn('статика PNG 1080×1350', out)
        self.assertIn('музыка не нужна', out)
        self.assertIn('QA PASS', out)
        code, _, err = self.cli('export', '--batch', str(self.batch), '--stills', '--prototype')
        self.assertEqual(code, 3); self.assertIn('incompatible_export', err)
        code, _, err = self.cli('export', '--batch', str(self.batch), '--stills')
        self.assertEqual(code, 4); self.assertIn('human_verdict_required', err)
        S.record_verdict(self.batch, self.ids[2], 'approve', 'polina')
        code, out, err = self.cli('export', '--batch', str(self.batch), '--stills')
        self.assertEqual(code, 0, err)
        self.assertTrue(out.strip().endswith('export-stills'))


class TemplateTests(unittest.TestCase):
    """S2 templates/layouts, injected DOM measurement."""

    def plan(self, cid, tid, layout, ratio, **kw):
        return anim.plan(cid, tid=tid, layout_variant=layout, ratio=ratio, size=3, **kw)

    def ids(self, spec, kind=None):
        return [l['id'] for l in spec['layers'] if kind is None or l['type'] == kind]

    def test_a15_dossier_card_three_masked_fields_and_label(self):
        # BRIEF-31 (REVIEW-31 §3): `flat` is ONE document (no inner card, no hook plate) and
        # `flat_record_first` is its real composition variant (record above, question below).
        # The old loop over ('flat', 'paper') pinned the BRIEF-30 paper fallback (card on
        # paper grain without art); `paper` is now the notebook page itself, so it moved to
        # the carrier test, and the no-art case is an honest `missing_surface` below.
        for layout in ('flat', 'flat_record_first'):
            for ratio in ('9:16', '4:5'):
                s = self.plan('C13', 'A15', layout, ratio)[0]
                C.validate_spec(s)
                self.assertEqual(Q.layout_qa(s, synthetic_layout(s))['status'], 'PASS', (layout, ratio))
                fields = [s['copy'][l['copy_ref']] for l in s['layers'] if l['id'].startswith('field_')]
                self.assertEqual(fields, ['Name', 'Phone', 'Address'])
                masks = [l for l in s['layers'] if l.get('mask_bar')]
                self.assertEqual(len(masks), 3)
                self.assertTrue(all(l['type'] == 'shape' and l['copy_ref'] is None for l in masks))
                self.assertEqual(len({l['bbox'][2] for l in masks}), 3)        # different mask lengths
                self.assertNotIn('Illustrative example', s['copy'].values())
                self.assertNotIn('kicker', s['copy'])
                self.assertEqual(s['copy']['hook'], 'How did that caller know your name?')
                # Native layers now declare every font_px, incl. the 36 px wordmark that
                # template.js always rendered (role `label`, min 30); so check each role's minimum.
                rules = C.read(C.PRESETS / 'readability.json')['roles']
                for l in s['layers']:
                    if l['copy_ref']:
                        self.assertGreaterEqual(l['font_px'], max(rules[Q.readability_role(l)]['min_px'],
                                                                  36 if l['id'] == 'wordmark' else 44), l['id'])
                self.assertFalse(any(l.get('note_card') for l in s['layers']))
                doc, = [l for l in s['layers'] if l.get('native_document')]
                inside = ('hook', 'record_title', 'field_0', 'field_1', 'field_2', 'body_line')
                for l in s['layers']:
                    if l['id'] in inside:      # hook, record and sub are printed on the one document
                        x, y, w, h = l['bbox']; dx, dy, dw, dh = doc['bbox']
                        self.assertTrue(dx <= x and dy <= y and x + w <= dx + dw and y + h <= dy + dh, (layout, ratio, l['id']))
                hook = next(l for l in s['layers'] if l['id'] == 'hook')
                title = next(l for l in s['layers'] if l['id'] == 'record_title')
                if layout == 'flat':
                    self.assertLess(hook['bbox'][1], title['bbox'][1])
                else:
                    self.assertLess(title['bbox'][1], hook['bbox'][1])
        # `paper` is the notebook page (carrier test) and refuses without it; 4:5 page and
        # 9:16 laptop cannot hold the approved sizes -> honest capacity refusals.
        with self.assertRaisesRegex(C.Refusal, 'missing_surface'):
            self.plan('C13', 'A15', 'paper', '9:16')
        with self.assertRaisesRegex(C.Refusal, 'missing_surface'):
            self.plan('C13', 'A15', 'laptop', '4:5')
        for layout, ratio in (('paper', '4:5'), ('laptop', '9:16')):
            with self.assertRaisesRegex(C.Refusal, 'capacity'):
                self.plan('C13', 'A15', layout, ratio)
        with self.assertRaisesRegex(C.Refusal, 'incompatible_ratio'):
            self.plan('C13', 'A15', 'flat', '1:1')

    def test_a16_checklist_authored_items_neutral_bullets(self):
        # BRIEF-31: C15 items are the REVIEW-31 §4 primary copy (was Request/Follow up/Re-check);
        # no inner list card on any layout; `dark` is a whole-canvas ink note (was an ink
        # note_card inside the light frame); `paper` is a documented style-only alias of `flat`.
        for layout in ('flat', 'paper', 'dark'):
            for ratio in ('9:16', '4:5'):
                s = self.plan('C15', 'A16', layout, ratio)[0]
                self.assertEqual(Q.layout_qa(s, synthetic_layout(s))['status'], 'PASS', (layout, ratio))
                items = [s['copy'][l['copy_ref']] for l in s['layers'] if l['id'].startswith('item_')]
                self.assertEqual(items, ['We file removal requests.', 'You skip the opt-out forms.',
                                         'We re-check every 30 days.'])
                bullets = [l for l in s['layers'] if l.get('neutral_bullet')]
                self.assertEqual(len(bullets), 3)
                self.assertTrue(all(l['copy_ref'] is None for l in bullets))
                self.assertFalse(any(l.get('note_card') for l in s['layers']))
                text = ' '.join(v for v in s['copy'].values()).lower()
                self.assertNotRegex(text, r'\b(removed|verified|deleted|done)\b')
        dark = self.plan('C15', 'A16', 'dark', '4:5')[0]
        self.assertEqual(dark['layers'][0]['panel_theme'], 'ink')               # whole canvas is the note
        self.assertTrue(any(l.get('process_line') for l in dark['layers']))
        self.assertTrue(all(l.get('open_circle') for l in dark['layers'] if l.get('neutral_bullet')))
        y = {l['id']: l['bbox'][1] for l in dark['layers']}
        self.assertLess(y['item_2'], y['hook'])                                   # actions first, thesis below
        # Style-only alias: identical boxes to flat, only the paper grain differs; never a
        # composition test in a `--vary layout_variant` pack.
        self.assertEqual(C.template('A16')['style_only_layouts'], {'paper': 'flat'})
        flat, paper = (self.plan('C15', 'A16', v, '4:5')[0] for v in ('flat', 'paper'))
        self.assertEqual([(l['id'], l['bbox']) for l in flat['layers']], [(l['id'], l['bbox']) for l in paper['layers']])
        self.assertTrue(paper['layers'][0].get('paper_grain') and not flat['layers'][0].get('paper_grain'))
        for base in ('flat', 'paper'):
            varied = anim.plan('C15', tid='A16', layout_variant=base, ratio='4:5', vary='layout_variant', size=4, mode='test')
            self.assertEqual([s['layout_variant'] for s in varied[1:]], ['dark'], base)   # notebook: no 4:5 page
        with self.assertRaisesRegex(C.Refusal, 'missing_role'):
            self.plan('C02', 'A16', 'flat', '9:16')               # C02 has no authored checklist items
        with self.assertRaisesRegex(C.Refusal, 'missing_surface'):
            self.plan('C15', 'A16', 'notebook', '9:16')
        with self.assertRaisesRegex(C.Refusal, 'capacity'):
            self.plan('C15', 'A16', 'notebook', '4:5')
        # Hyphenated words never break at the hyphen (same mechanism as A10 re-check).
        body = next(l for l in dark['layers'] if l['id'] == 'body_line')
        self.assertEqual(body['safe_spans'], ['Re-checked'])

    def test_carriers_full_bleed_art_card_on_surface_and_scrimmed_body(self):
        # BRIEF-31 replaced the BRIEF-30 geometry this test pinned (note_card inside the
        # surface, scrimmed `sub` over the photo, laptop 9:16 and notebook 4:5): text is now
        # printed directly on the registered page/screen (no note_card), laptop is 4:5 only
        # and the notebook page 9:16 only (honest `capacity` elsewhere). Same intent: the
        # art is a full-bleed uniform cover and every on-carrier string stays on the surface.
        with fixture('with_surface'):
            cases = [('C13', 'A15', 'paper', 'art_22_surface_notebook_9x16', '9:16'),
                     ('C13', 'A15', 'laptop', 'art_29_surface_laptop_4x5', '4:5'),
                     ('C15', 'A16', 'notebook', 'art_22_surface_notebook_9x16', '9:16')]
            for cid, tid, layout, art_id, ratio in cases:
                s = self.plan(cid, tid, layout, ratio)[0]
                w, h = C.RATIOS[ratio]
                self.assertEqual(s['art']['art_id'], art_id)
                art = next(l for l in s['layers'] if l['id'] == 'art')
                self.assertEqual(art['bbox'], [0, 0, w, h])
                self.assertFalse(any(l.get('note_card') or l.get('local_scrim') for l in s['layers']), (cid, layout))
                sx, sy, sw, sh = A.surface_box(s['art'], w, h, [0, 0, w, h])
                on = [l for l in s['layers'] if l.get('surface')]
                printed = {'paper': {'hook', 'record_title', 'field_0', 'body_line'},
                           'notebook': {'hook', 'item_0', 'item_2', 'body_line'},
                           'laptop': {'record_title', 'field_0', 'field_2'}}[layout]
                self.assertTrue(printed <= {l['id'] for l in on}, (layout, [l['id'] for l in on]))
                for l in on:   # printed inside the page/screen, inset >= 24 px
                    x, y, bw, bh = l['bbox']
                    self.assertEqual(l['group'], 'surface:' + art_id)
                    self.assertTrue(sx + 24 <= x and sy + 24 <= y and x + bw <= sx + sw - 24 and y + bh <= sy + sh - 24, (layout, l['id']))
                for l in s['layers']:  # CTA and honesty are an ad footer outside the carrier
                    if l['id'] == 'cta' or l['id'].startswith('label_'):
                        self.assertFalse(l.get('surface'))
                        self.assertGreaterEqual(l['bbox'][1], sy + sh - 1, (layout, l['id']))
                if layout == 'laptop':   # hook above the lid, sub below the base
                    hook = next(l for l in s['layers'] if l['id'] == 'hook')
                    body = next(l for l in s['layers'] if l['id'] == 'body_line')
                    self.assertLessEqual(hook['bbox'][1] + hook['bbox'][3], sy)
                    self.assertGreaterEqual(body['bbox'][1], sy + sh)
                self.assertEqual(Q.layout_qa(s, synthetic_layout(s))['status'], 'PASS', (cid, layout, ratio))
            msg = self.plan('C14', 'A04', 'message', '9:16')[0]
            self.assertEqual(msg['art']['art_id'], 'art_20_surface_phone_screen_9x16')
            self.assertEqual(msg['copy']['sender'], 'Road Notice')
            self.assertEqual(msg['copy']['message'], 'Toll payment reminder. Please review the details.')
            self.assertNotIn('/', msg['copy']['message'])
            self.assertFalse({'Illustrative example', 'Dramatization'} & set(msg['copy'].values()))
            on_phone = {l['id'] for l in msg['layers'] if l['group'].startswith('surface:')}
            self.assertTrue({'sender', 'message'} <= on_phone and 'hook' not in on_phone and 'cta' not in on_phone)
            self.assertFalse(any(l.get('note_card') for l in msg['layers']))
            self.assertEqual([l['id'] for l in msg['layers'] if l.get('message_bubble')], ['message'])   # one bubble
            art = next(l for l in msg['layers'] if l['id'] == 'art')
            vx, vy, vw, vh = art['clip_viewport']
            ax, ay, aw, ah = art['bbox']
            iw, ih = A.record(art['art_id'])['size']
            self.assertAlmostEqual(aw / iw, ah / ih)                                  # one uniform scale
            self.assertTrue(ax <= vx and ay <= vy and ax + aw >= vx + vw and ay + ah >= vy + vh)   # crop is full
            sx, sy, sw, sh = A.surface_box(msg['art'], 1080, 1920, art['bbox'])
            self.assertGreaterEqual(sw, 400)
            for l in msg['layers']:
                if l['id'] in ('sender', 'message'):
                    x, y, bw, bh = l['bbox']
                    self.assertTrue(sx + 16 <= x and x + bw <= sx + sw - 16 and vy <= y and y + bh <= vy + vh, l['id'])
                elif l['id'] in ('hook', 'body_line', 'cta') or l['id'].startswith('label_'):
                    self.assertGreaterEqual(l['bbox'][1], vy + vh, l['id'])           # below the photo crop
                    self.assertLessEqual(l['bbox'][1] + l['bbox'][3], 1560, l['id'])
            self.assertEqual(Q.layout_qa(msg, synthetic_layout(msg))['status'], 'PASS')
            for layout, ratio in (('paper', '4:5'), ('laptop', '9:16')):
                with self.assertRaisesRegex(C.Refusal, 'capacity'):
                    self.plan('C13', 'A15', layout, ratio)
            with self.assertRaisesRegex(C.Refusal, 'capacity'):
                self.plan('C14', 'A04', 'message', '4:5')
            self.assertNotRegex(' '.join(msg['copy'].values()), r'https?://|www\.|\$\d|\bQR\b')
            # flat/dark take no carrier art: a locked art never relabels them.
            tmpl = C.template('A16'); s = self.plan('C15', 'A16', 'notebook', '9:16')[0]
            with self.assertRaisesRegex(C.Refusal, 'incompatible_art'):
                C.compile_layers(tmpl, '9:16', s['copy'], 'PAS', s['art'], 'flat')
            # message accepts only its registered phone-screen surfaces.
            with self.assertRaisesRegex(C.Refusal, 'incompatible_art'):
                C.compile_layers(C.template('A04'), '9:16', msg['copy'], 'PAS', A.reference(A.record('art_06_A04_poster_9x16')), 'message')
        with self.assertRaisesRegex(C.Refusal, 'missing_surface'):
            self.plan('C14', 'A04', 'message', '9:16')          # base12: no phone-screen surface

    def test_a02_photo_scenario_question_card_without_phone_ui(self):
        s = self.plan('C02', 'A02', 'photo_scenario', '9:16')[0]
        ids = self.ids(s)
        self.assertTrue({'art', 'photo_scrim', 'hook', 'scenario_line', 'cta'} <= set(ids))
        self.assertFalse({'notification', 'status_bar', 'phone', 'note_card'} & set(ids))
        self.assertEqual(next(l for l in s['layers'] if l['id'] == 'art')['bbox'], [0, 0, 1080, 1920])
        self.assertTrue(next(l for l in s['layers'] if l['id'] == 'hook')['local_scrim'])
        self.assertNotIn('Illustrative example', s['copy'].values())
        self.assertEqual(Q.layout_qa(s, synthetic_layout(s))['status'], 'PASS')
        with self.assertRaisesRegex(C.Refusal, 'capacity'):
            self.plan('C02', 'A02', 'photo_scenario', '1:1')

    def test_new_templates_and_layouts_stay_out_of_existing_rotations(self):
        self.assertEqual(C.AUTO_TEMPLATES, ('A03', 'A01', 'A02', 'A13', 'A04', 'A06', 'A05', 'A10', 'A14'))
        self.assertEqual(C.TEMPLATES, C.AUTO_TEMPLATES + ('A15', 'A16', 'A17'))
        for seed in range(12):
            self.assertIn(anim.plan('C02', tid='auto', seed=seed, size=3)[0]['template']['id'], C.AUTO_TEMPLATES)
        for spec in anim.plan('C02', tid='A03', vary='template', size=4, mode='test'):
            self.assertIn(spec['template']['id'], C.AUTO_TEMPLATES)
        for tid in ('A02', 'A04'):
            for spec in anim.plan('C02', tid=tid, vary='layout_variant', size=4, mode='test'):
                self.assertNotIn((tid, spec['layout_variant']), Lay.UI_LAYOUTS)

    def test_capabilities_list_templates_layouts_and_still_actions(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(F.main(['anim', 'capabilities']), 0)
        cap = json.loads(out.getvalue())
        self.assertTrue({'A15', 'A16'} <= set(cap['templates']))
        # BRIEF-31: + A15 `flat_record_first`; laptop 4:5, notebook page/message 9:16 only
        # (were 9:16 + 4:5); A16 `paper` is declared a style-only alias of `flat`.
        self.assertEqual(cap['layouts']['A15'], ['paper', 'laptop', 'flat', 'flat_record_first'])
        self.assertEqual(cap['layouts']['A16'], ['paper', 'dark', 'notebook', 'flat'])
        self.assertIn('photo_scenario', cap['layouts']['A02'])
        self.assertIn('message', cap['layouts']['A04'])
        self.assertEqual(cap['art_requirements']['A04']['message']['kind'], 'surface')
        self.assertEqual(cap['layout_ratios']['A15']['laptop'], ['4:5'])
        self.assertEqual(cap['layout_ratios']['A15']['paper'], ['9:16'])
        self.assertEqual(cap['layout_ratios']['A16']['notebook'], ['9:16'])
        self.assertEqual(cap['layout_ratios']['A04']['message'], ['9:16'])
        self.assertEqual(cap['style_only_layouts'], {'A16': {'paper': 'flat'}})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(F.main(['capabilities', '--json']), 0)
        actions = json.loads(out.getvalue())['command_actions']['anim']
        self.assertIn('--only', actions['still']['options'])
        self.assertIn('--still', actions['verdict']['options'])
        self.assertIn('--stills', actions['export']['options'])


class ConceptTests(unittest.TestCase):
    """S3 draft concepts: status, validation, copy gates, honest adaptations."""

    @classmethod
    def setUpClass(cls):
        cls.p = pb.load_presets()
        cls.c = {c['id']: c for c in cls.p['concepts']}
        cls.h = {h['id']: h for h in cls.p['hooks']}

    def test_drafts_validate_and_follow_hook_tags(self):
        self.assertEqual(co.validate_concepts(self.p), [])
        for cid, hid in (('C13', 'H087'), ('C14', 'H077'), ('C15', 'H129')):
            c, h = self.c[cid], self.h[hid]
            self.assertEqual(c['status'], 'draft')
            self.assertEqual(c['hook_ids'], [hid])
            self.assertEqual(c['angle'], h['angle'], cid)      # no cross-angle exemption
            self.assertIn(c['awareness'], h['awareness'])
            self.assertTrue(not h['personas'] or set(c['personas']) <= set(h['personas']))
        self.assertEqual(self.c['C13']['angle'], 'spam_calls')
        self.assertEqual(self.c['C14']['angle'], 'fake_sites')
        self.assertNotIn('hook_angle_adaptations', self.c['C13'])

    def test_new_strings_pass_lint_and_guardrails(self):
        g = self.p['guardrails']
        ui = [v for t in ('A15', 'A16') for v in C.template(t)['ui_strings'].values()]
        for cid in NEW:
            c = self.c[cid]; meta = self.h[c['hook_ids'][0]]
            proof = self.p['angles'][c['angle']].get('proof_points', [])
            labels = c['copy_labels']
            candidates = [({'hook': meta['text'], 'labels': labels}, meta), ({'sub': c['sub'], 'labels': labels}, {}),
                          ({'cta': c['cta'], 'labels': labels}, {})]
            candidates += [({'sub': v, 'labels': labels}, {}) for v in list(c.get('static_formula_roles', {}).values()) + labels + ui]
            for cand, m in candidates:
                self.assertEqual([i for i in lint_item(cand, m, g) if i['level'] == 'block'], [], (cid, cand))
                pb.check_guardrails(cand, '', g, proof, False)   # raises on a violation
        # The anim copy gate (lint + guardrails + free-scope) over the full planned copy maps.
        for cid, tid, layout in (('C13', 'A15', 'flat'), ('C15', 'A16', 'flat')):
            s = anim.plan(cid, tid=tid, layout_variant=layout, ratio='9:16', size=3)[0]
            self.assertTrue(C.lint_copy(s['copy'], s['copy_sources'], self.p))

    def test_scene_adaptation_is_draft_only_data_driven_and_lapses(self):
        def errors(mutate):
            p = copy.deepcopy(self.p); mutate(p, next(c for c in p['concepts'] if c['id'] == 'C14'))
            return [e for e in co.validate_concepts(p) if e.startswith('C14')]
        self.assertEqual(errors(lambda p, c: None), [])
        self.assertTrue(errors(lambda p, c: c.update(status='approved')))
        self.assertTrue(errors(lambda p, c: c['scene_angle_adaptation'].update(reason=' ')))
        self.assertTrue(errors(lambda p, c: c['scene_angle_adaptation'].update(target_angle='spam_calls')))
        self.assertTrue(errors(lambda p, c: c.pop('scene_angle_adaptation')))
        self.assertTrue(errors(lambda p, c: c.update(alt_scenes=['S05'])))   # never extends to alt scenes
        # Lapses once a registered scene carries the angle: the concept must move to it.
        self.assertTrue(errors(lambda p, c: p['scenes']['S09']['angles'].append('fake_sites')))
        # Data-driven: renaming the scene ID keeps it valid.
        def rename(p, c):
            p['scenes']['Z99'] = dict(p['scenes'].pop('S04'), id='Z99')
            for x in p['concepts']:
                if x.get('grid'): continue  # authored grids have no scene ID
                x['scene'] = 'Z99' if x['scene'] == 'S04' else x['scene']
        self.assertEqual(errors(rename), [])

    def test_cta_and_copy_labels_are_bounded_and_additive(self):
        def errors(cid, **change):
            p = copy.deepcopy(self.p); next(c for c in p['concepts'] if c['id'] == cid).update(change)
            return [e for e in co.validate_concepts(p) if e.startswith(cid)]
        self.assertTrue(errors('C13', cta='Remove your data now'))
        self.assertTrue(errors('C13', copy_labels=['Verified']))
        snap, _, _ = anim.resolve('C14')
        self.assertEqual(snap['copy']['cta'], 'Check your email free')
        self.assertEqual(snap['copy']['labels'], [])
        snap, _, _ = anim.resolve('C15')
        self.assertEqual(snap['copy']['cta'], 'Check your email free')   # PrA default CTA replaced by authored one
        self.assertEqual(snap['copy']['labels'], [])


@unittest.skipUnless(os.name == 'nt' and os.environ.get('FACTORY_SKIP_LIVE') != '1', 'ENVIRONMENT-LIMITED: Chromium + Windows OCR')
class LiveStillTests(unittest.TestCase):
    """ENVIRONMENT-LIMITED: real Chromium DOM capture + Windows OCR (no ffmpeg render, no credits)."""

    def test_live_still_c15_a16_flat(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            b = anim.save_pack(anim.plan('C15', tid='A16', layout_variant='flat', ratio='4:5', size=3, motion='none'),
                               Path(tmp) / 'out-anim')
            try:
                qa = S.still_batch(b, only=[anim.load_pack(b, check_music=False)['specs'][0]['id']])
            except (ImportError, OSError) as exc:
                self.skipTest('Chromium/Playwright unavailable: ' + str(exc))
            (iid, r), = qa.items()
            if r['text'].get('ocr_lines') is None:
                self.skipTest('Windows OCR unavailable')
            self.assertEqual(r['technical']['status'], 'PASS')
            self.assertEqual(r['technical']['size'], [1080, 1350])
            self.assertEqual(r['layout']['status'], 'PASS', r['layout'])
            self.assertEqual(r['text']['status'], 'PASS', r['text'].get('role_lines'))
            self.assertEqual(r['status'], 'PASS')


install(globals())


if __name__ == '__main__':
    unittest.main()
