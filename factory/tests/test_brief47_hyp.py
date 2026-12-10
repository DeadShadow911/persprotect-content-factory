"""Wave 47: lessons 6–7 "why it works" as a hypothesis — experiment plan, results report from a learn snapshot, and the exports that
register lesson files so the report can find them. Offline."""
import os
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests.test_brief30 import write_png
from core import read_json, write_json, now_iso
from prompt_builder import load_presets
import lesson_hypothesis as H


def ad(name, spend, purchases, first='2026-10-10', last='2026-10-18'):
    return dict(name=name, id=name, status='ACTIVE', spend=spend, purchases=purchases, clicks=spend, leads=max(1, spend // 10), impressions=spend * 20,
                first_day=first, last_day=last)


class Brief47Hypothesis(Base):
    def snapshot(self, ads):
        today = now_iso()[:10]
        write_json(self.state / 'learn' / 'latest.json', dict(schema=2, date=today, observed_at=today + 'T10:00:00+03:00',
                                                               sources=dict(posthog=dict(ok=True), admin=dict(ok=True)), ads=ads, weekly=[],
                                                               registry=[], stripe=[], competitors={}))

    def test_plan_freezes_hook_angle_offer_and_uses_the_project_criterion(self):
        'L7.25 L6.11'
        plan = H.plan('L7', 'H088', 'spam_calls', 'ab-spam')
        self.assertEqual([r['format'] for r in plan['rows']], ['diagnostic_preview', 'character_text'])
        self.assertTrue(all(r['hook'] == 'H088' and r['angle'] == 'spam_calls' and r['offer'] == 'ab-spam' for r in plan['rows']))
        self.assertIn('≥ 5 purchases at CPA ≤ $80', plan['decision_rule'])
        self.assertEqual((plan['status'], plan['automatic_launch']), ('awaiting_results', False))
        video = H.plan('L6', 'H075', 'spam_calls', 'ab-spam')
        self.assertEqual([r['format'] for r in video['rows']], ['emotion_hook', 'ugc_talking_presenter'])
        from lesson_workflows import advance
        decision = dict(plan_sha256=plan['plan_sha256'], rule=plan['decision_rule'], evidence='Max: сравнил', approved_by='max', winner='diagnostic_preview',
                        results=[dict(variant=v, period=['2026-10-10', '2026-10-18'], source='learn', spend=100, events=2,
                                      slice=dict(hook='H088', angle='spam_calls', offer='ab-spam', period=['2026-10-10', '2026-10-18'], setup='ABO', event='Purchase'))
                                 for v in plan['variants']])
        nxt = advance(plan, decision, ['ab-spam', 'ab-spam-2'])                     # the tagged plan is accepted by the decision step
        self.assertEqual((nxt['stage'], nxt['frozen']['format']), ('offer', 'diagnostic_preview'))

    def test_report_joins_ad_results_to_registered_lesson_files(self):
        'L7.25 L6.11'
        write_json(self.state / 'registry.json', dict(items={
            'AIF_001_v1_4x5': dict(id='AIF_001_v1_4x5', format='diagnostic_preview', angle='spam_calls', hook_id='H088'),
            'AIF_002_v1_4x5': dict(id='AIF_002_v1_4x5', format='character_text', angle='spam_calls', hook_id='H088'),
            'AIF_004_v1_4x5': dict(id='AIF_004_v1_4x5', format='character_text', angle='spam_calls', hook_id='H001')}))
        vif = self.root / 'state-vif'                                               # lesson-6 clips are exported by vif.py into its own state
        vif.mkdir(exist_ok=True)
        write_json(vif / 'registry.json', dict(items={'VIV_003_v1_9x16': dict(id='VIV_003_v1_9x16', format='emotion_hook', angle='spam_calls', hook_id='H075')}))
        self.snapshot([ad('AIF_001_v1_4x5.png', 400, 6), ad('AIF_002_v1_4x5.png', 300, 0), ad('AIF_004_v1_4x5.png', 500, 9),
                       ad('VIV_003_v1_9x16.mp4', 90, 1)])
        loose = H.report('L7', self.state, vif_state=vif)
        self.assertEqual(loose['status'], 'comparability_not_checked')              # without the plan nothing is called comparable
        plan = H.plan('L7', 'H088', 'spam_calls', 'ab-spam', state=self.state)
        report = H.report('L7', self.state, plan_path=plan['path'], vif_state=vif)
        self.assertEqual((report['lesson_format']['files'], report['lesson_format']['purchases']), (1, 6))
        self.assertEqual(report['lesson_format']['verdict'], 'meets the winner criterion')
        self.assertEqual(report['control_format']['verdict'], 'meets the stop rule')
        self.assertEqual(report['control_format']['files'], 1)                      # the control file with another hook is left out
        self.assertIn('AIF_004_v1_4x5', report['skipped_other_hook_or_angle'])
        self.assertEqual((report['status'], report['lesson_format']['cpl'], report['lesson_format']['ctr']), ('awaiting_max_conditions', 10.0, 0.05))
        self.assertFalse(report['stale'])
        from lesson_workflows import advance
        draft = report['decision_draft']
        self.assertIn('same optimisation event and attribution', draft['conditions_to_confirm'])
        decision = dict(draft, winner='diagnostic_preview', evidence='Max: прочитал отчёт', approved_by='max')
        with self.assertRaises(ValueError):
            advance(H.load_plan(plan['path'], 'L7'), decision, ['ab-spam', 'ab-spam-b'])   # unconfirmed conditions: no comparable slice yet
        with self.assertRaises(ValueError):
            advance(H.load_plan(plan['path'], 'L7'), dict(decision, results=[dict(r, slice={'x': 1}) for r in draft['results']]), ['a', 'b'])
        confirmed = dict(draft['known'], offer='ab-spam', setup='same ABO campaign', event='Purchase 7d click')    # what Max confirms
        decision['results'] = [dict(r, slice=confirmed) for r in draft['results']]
        self.assertEqual(advance(H.load_plan(plan['path'], 'L7'), decision, ['ab-spam', 'ab-spam-b'])['stage'], 'offer')
        self.snapshot([ad('AIF_001_v1_4x5.png', 400, 6, '2026-10-01', '2026-10-18'), ad('AIF_002_v1_4x5.png', 300, 0, '2026-10-18', '2026-10-18')])
        apart = H.report('L7', self.state, plan_path=plan['path'], vif_state=vif)
        self.assertEqual(apart['status'], 'periods_differ')                        # sums over different windows: no draft
        self.assertNotIn('decision_draft', apart)
        self.snapshot([ad('AIF_001_v1_4x5.png', 400, 6), ad('AIF_002_v1_4x5.png', 300, 0), ad('VIV_003_v1_9x16.mp4', 90, 1)])
        l6 = H.report('L6', self.state, plan_path=H.plan('L6', 'H075', 'spam_calls', 'ab-spam', state=self.state)['path'], vif_state=vif)
        self.assertEqual(l6['lesson_format']['files'], 1)                           # the clip registered by vif.py is found
        self.assertEqual(l6['lesson_format']['verdict'], 'not enough data for a decision')
        self.assertEqual(l6['status'], 'awaiting_results')                          # no control files yet: no comparison claimed
        self.assertIn('not measured', l6['not_measured'])                           # hold rate is said to be missing, not guessed

    def test_exports_register_lesson_files_for_the_report(self):
        'L7.25 L6.11'
        import diagnostics as D
        import diagnostic_render as R
        from textcheck import expected_strings
        from anim_compile import RATIOS, file_hash
        p = load_presets()
        spec = dict(subniche=['spam_calls'], persona='woman_55', hook='H088', funnel='spam-b', parameters=['q1', 'q3', 'q4'],
                    cta='Take the free check', style='selector_matrix', constraints=[], language='en-US', placement='meta_feed_4x5')
        batch = D.plan(p, spec, self.out, self.state)
        bdir = self.out / batch['batch_id']
        item = read_json(bdir / 'batch.json')['items'][0]
        wanted = expected_strings(item)

        def rasterizer(it, media, doc):
            w, h = RATIOS[it['ratio']]
            write_png(media, w, h)
            folder = media.parent / (it['id'] + '.crops')
            folder.mkdir(exist_ok=True)
            clips = []
            for n, t in enumerate(wanted):
                path = folder / f'{n:02d}.png'
                write_png(path, 30 + n, 20)
                clips.append(dict(text=t, path=str(path), sha256=file_hash(path)))
            proof = media.parent / (it['id'] + '.proof.png')
            write_png(proof, 60, 60)
            return dict(overflow=False, clips=clips, texts=[dict(text=t, box=[0, 0, 1, 1], color='rgb(0, 0, 0)', bg='rgb(255, 255, 255)') for t in wanted],
                        proof=dict(path=str(proof), sha256=file_hash(proof), order=wanted, crops=[c['sha256'] for c in clips]))
        R.render_batch(bdir, rasterizer=rasterizer, engine=lambda path: wanted)
        R.verdict(bdir, item['id'], 'approve', 'Polina', 'ok')
        R.export(bdir, self.state)
        registry = read_json(self.state / 'registry.json')['items']
        self.assertEqual(registry[item['id']]['format'], 'diagnostic_preview')
        self.assertEqual(registry[item['id']]['hook_id'], 'H088')
        import emotion_hook as E
        from factory.tests.test_brief47_l6 import vcritic, MEDIA, timed_words
        start = E.start('scammers')['lines']['first_person']
        card = E.lock('scammers', 'crying', 'first_person', 'speech', 'decision', duration=10, context=[start[0]['id']], message=start[1]['id'],
                      resolution='Take the free check')
        clip = self.root / 'final.mp4'
        clip.write_bytes(b'final approved clip')
        with self.assertRaises(ValueError):
            E.export(card, clip, self.out, self.state)                              # no human verdict yet

        def frames(video, dest, n=7, name='frame-{}.png'):
            out = []
            for i in range(n):
                path = Path(dest) / name.format(i)
                write_png(path, 72, 128)
                out.append(path)
            return out
        said = timed_words(card)
        qc = E.video_qc(card, clip, self.state, runner=vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), extractor=frames,
                        reader=lambda p: [], transcriber=lambda v: dict(words=said), prober=lambda v: MEDIA,
                        ocr_sampler=lambda v, d: [dict(second=i * 0.5, path=p) for i, p in enumerate(frames(v, d, 20, 'ocr-{:03d}.png'))])
        self.assertEqual(qc['status'], 'PASS', qc['blocking'])
        E.verdict(card, clip, qc, self.state, 'approve', 'Polina', 'natural, structure clear')
        done = E.export(card, clip, self.out, self.state)
        self.assertTrue(done['id'].startswith('VIV_'))
        rec = read_json(self.state / 'registry.json')['items'][done['id']]
        self.assertEqual((rec['format'], rec['hook_id']), ('emotion_hook', start[1]['id']))   # the report can match the clip by its hook
