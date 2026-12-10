"""Explainer videos (30.10.2026): template contract, script and text policy, voice cache and exact-word check, timeline and its inputs,
render orchestration with a watchdog, QA, verdict and export chain, write scope, CLI.

Pure-logic tests with an injected voice, probe, ffmpeg and browser: no network, no credits, no Chromium or ffmpeg.
ENVIRONMENT-LIMITED: `LiveExplainerTests` — real Chromium (Playwright from competitors/.venv) loads the real template, checks every caption
in the DOM and draws preview frames (FACTORY_TEST_LIVE=1); `FfmpegExplainerTests` — the poster check decodes real JPEGs (FACTORY_TEST_FFMPEG=1).
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import explainer as E
import explainer_render as R
from anim_compile import Refusal
from core import read_json, write_json
from factory import factory as F

ROOT = HERE / '.test-explainer'


class Voice:
    """Writes what explainer_tts.py writes: <i>.mp3 and word timings; `words` can rewrite the spoken words of a line, `fail_at`
    stops like a dropped connection after the lines before it were written."""
    def __init__(self, words=None, fail_at=None):
        self.calls, self.words, self.fail_at = [], words or {}, fail_at

    def __call__(self, request, vdir):
        self.calls.append([line['i'] for line in request['lines']])
        for line in request['lines']:
            if line['i'] == self.fail_at:
                raise Refusal('voice_failed', 'connection reset', 4)
            (Path(vdir) / f"{line['i']:02d}.mp3").write_bytes(b'ID3' + bytes(4000) + line['text'].encode())
            spoken = self.words.get(line['i'], lambda ws: ws)(line['text'].split())
            (Path(vdir) / f"{line['i']:02d}.json").write_text(json.dumps([{'t': k * .3, 'd': .25, 'w': w} for k, w in enumerate(spoken)]),
                                                              encoding='utf-8')


def probe_len(path):
    return 1.5 + len(Path(path).read_bytes()) / 40000


def runner(args):
    """ffmpeg stand-in: the output (last argument) is the concatenation of the inputs."""
    ins = [Path(args[k + 1]) for k, a in enumerate(args) if a == '-i']
    Path(args[-1]).write_bytes(b''.join(p.read_bytes() for p in ins if p.is_file()) or b'x')


class Page:
    clipped = set()      # caption texts the fake browser reports as not fitting

    def __init__(self):
        self.tl, self.shots, self.loaded = None, 0, None

    def set_viewport_size(self, size):
        self.size = size

    def goto(self, uri):
        assert uri.startswith('file:'), uri

    def evaluate(self, js, arg=None):
        if 'load(' in js:
            self.tl, self.loaded = arg
            return {'fonts': True, 'scenes': [it['scene'] for it in self.tl['items']]}
        if 'probe(' in js:
            cap = next((c['text'] for it in self.tl['items'] for c in it['caps'] if c['start'] - .05 <= arg < c['end']), '')
            return {'cap': R.shown(cap), 'cap_opacity': 1 if cap else 0, 'cap_fits': cap not in Page.clipped,
                    'scenes': {it['scene']: 1 if it['scene_start'] <= arg <= it['scene_end'] else 0 for it in self.tl['items']}}
        return None

    def screenshot(self, type=None, quality=None, path=None):
        self.shots += 1
        if path:
            Path(path).write_bytes(b'png')
        return b'\xff\xd8frame\xff\xd9'


class States:
    pages = []

    def __init__(self, batch):
        self.browser = self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def new_page(self):
        States.pages.append(Page())
        return States.pages[-1]


class Sink:
    def __init__(self, owner):
        self.frames, self.owner = 0, owner

    def write(self, data):
        if self.owner.broken:
            raise BrokenPipeError('pipe closed')
        if self.owner.hang:
            self.owner.killed.wait(5)
            raise BrokenPipeError('killed')
        self.frames += 1

    def close(self):
        pass


class Encoder:
    made, content, broken, hang = [], b'silent-video' * 4, False, False

    def __init__(self, args, stdin=None, stderr=None):
        self.out, self.killed = Path(args[-1]), threading.Event()
        self.stdin = Sink(self)
        Encoder.made.append(self)

    def kill(self):
        self.killed.set()

    def wait(self, timeout=None):
        if self.broken or self.killed.is_set():
            return 1
        self.out.write_bytes(Encoder.content)
        return 0


def good_probe(spec, tl):
    def probe(path):
        size = spec['sizes'][Path(path).stem.split('-', 1)[1]]
        return {'streams': [{'codec_type': 'video', 'codec_name': 'h264', 'pix_fmt': 'yuv420p', 'color_range': 'tv', 'width': size['width'],
                             'height': size['height'], 'avg_frame_rate': f"{spec['fps']}/1", 'duration': str(tl['total'])},
                            {'codec_type': 'audio', 'codec_name': 'aac', 'sample_rate': '48000', 'channels': 2, 'duration': str(tl['total'] - .01)}]}
    return probe


def loud_ok(path):
    return {'input_i': '-16.10', 'input_tp': '-1.80'}


def poster_ok(spec):
    return lambda path: {'ok': True, 'size': [spec['sizes'][Path(path).stem.split('-', 1)[1]][k] for k in ('width', 'height')]}


def edit_spec(batch, change):
    """What a later factory version or a test needs: change the frozen batch and freeze it again (by hand it is refused)."""
    spec = read_json(batch / 'explainer.json')
    change(spec)
    write_json(batch / 'explainer.json', E.freeze(spec))
    return spec


class Base(unittest.TestCase):
    def setUp(self):
        ROOT.mkdir(exist_ok=True)
        self.root = Path(tempfile.mkdtemp(dir=ROOT))
        States.pages, Encoder.made, Page.clipped = [], [], set()
        Encoder.content, Encoder.broken, Encoder.hang = b'silent-video' * 4, False, False

    def tearDown(self):
        shutil.rmtree(self.root)
        try:
            ROOT.rmdir()
        except OSError:
            pass

    def batch(self, **kw):
        return E.new('spam_calls', out=self.root, **kw)

    def built(self):
        """A batch voiced, timed and rendered with stand-ins for every external tool."""
        b = self.batch()
        E.voice(b, runner=Voice())
        E.timeline(b, probe=probe_len, runner=runner)
        E.render(b, states=States, runner=runner, encoder=Encoder)
        return b

    def passed(self):
        b = self.built()
        spec, tl = read_json(b / 'explainer.json'), read_json(b / 'timeline.json')
        self.assertEqual(E.qa(b, probe=good_probe(spec, tl), loud=loud_ok, poster=poster_ok(spec))['status'], 'PASS')
        return b, spec, tl


class ExplainerTests(Base):
    # ── template ────────────────────────────────────────────────────────────────────────────────────────────────────────
    def test_every_template_keeps_its_contract(self):
        self.assertIn('spam_calls', E.templates())
        for tid in E.templates():
            tpl, html = E.template(tid), (E.TEMPLATES / tid / 'template.html').read_text(encoding='utf-8')
            self.assertEqual([line['scene'] for line in tpl['script']], tpl['scenes'])
            self.assertIn(tpl['purpose'], ('landing', 'ad'))
            self.assertEqual(E.check_script(tpl['script'], tpl), tpl['script'])
            for name in ('window.load', 'window.probe', 'window.showPoster', 'function render(', 'cap_fits'):
                self.assertIn(name, html)
            fn = re.search(r'const FN = \{([^}]*)\}', html).group(1)
            self.assertEqual(sorted(re.findall(r'(\w+):', fn)), sorted(tpl['scenes']), 'every scene needs an animation in FN')
            self.assertNotRegex(html, r'https?://', 'the render is offline: no network fonts or pictures')
            code = re.sub(r'//[^\n]*', '', html)
            self.assertNotRegex(code + ''.join(tpl['visual_text']), '[✓⊘]', 'Geist has no ✓ ⊘: draw them as SVG')
            for url in re.findall(r'url\(([^)]+)\)', html) + re.findall(r'src="([^"]+)"', html):
                self.assertTrue((E.TEMPLATES / tid / url.strip('\'"')).resolve().is_file(), url)
            self.assertEqual(set(tpl['formats']), {'wide', 'square'})

    # ── new: script, text policy, validation ───────────────────────────────────────────────────────────────────────────
    def test_new_freezes_template_text_voice_and_lint_notes(self):
        spec = read_json(self.batch() / 'explainer.json')
        tpl = E.template('spam_calls')
        self.assertTrue(spec['id'].startswith('EXP-'))
        self.assertEqual((spec['script'], spec['purpose'], spec['credits']), (tpl['script'], 'landing', 0))
        self.assertEqual(spec['voice'], {'name': 'en-US-AndrewNeural', 'rate': '-6%', 'package': E.TTS_PACKAGE})
        self.assertEqual(spec['template_sha'], E.template_sha('spam_calls'))
        rules = {(f['where'], f['rule']) for f in spec['lint']}
        self.assertIn(('visual_text', 'site_count'), rules)       # «499 sites covered» is fine on the landing, not in a Meta ad
        self.assertIn('landing', spec['text_policy'])
        self.assertNotEqual(self.batch().name, spec['id'], 'each new batch claims its own id')

    def test_a_hand_edited_batch_is_refused(self):
        b = self.batch()
        spec = read_json(b / 'explainer.json')
        spec['pacing']['gap'] = 0.1
        write_json(b / 'explainer.json', spec)
        with self.assertRaises(Refusal) as ctx:
            E.voice(b, runner=Voice())
        self.assertEqual(ctx.exception.reason, 'batch_edited')

    def test_custom_script_needs_evidence_the_template_scenes_and_wrappable_words(self):
        tpl = E.template('spam_calls')
        lines = [dict(line) for line in tpl['script']]
        lines[7]['say'] = lines[7]['cap'] = 'And we alert you when your email shows up in a new leak.'
        path = self.root / 'script.json'
        write_json(path, lines)
        with self.assertRaises(Refusal) as ctx:
            self.batch(script_file=path)
        self.assertEqual(ctx.exception.reason, 'evidence_required')
        spec = read_json(self.batch(script_file=path, evidence='Max 30.10: «так и скажи про утечку»') / 'explainer.json')
        self.assertEqual((spec['script'][7]['say'], spec['script_source']['kind']), (lines[7]['say'], 'file'))
        for bad, reason in ((lines[1:] + lines[:1], 'script_scenes'), ([dict(x, say='') if i == 2 else x for i, x in enumerate(lines)], 'script_text'),
                            ([dict(x, cap='Visit ' + 'a' * 40) if i == 2 else x for i, x in enumerate(lines)], 'script_text')):
            write_json(path, bad)
            with self.assertRaises(Refusal) as ctx:
                self.batch(script_file=path, evidence='x')
            self.assertEqual(ctx.exception.reason, reason)

    def test_ad_purpose_turns_dossier_blocks_into_a_refusal(self):
        tpl = dict(E.template('spam_calls'), purpose='ad')
        with patch.object(E, 'template', return_value=tpl), self.assertRaises(Refusal) as ctx:
            self.batch()
        self.assertEqual((ctx.exception.reason, ctx.exception.code), ('text_gate', 2))
        self.assertEqual(list(self.root.iterdir()), [], 'a refused batch leaves nothing behind')

    def test_ad_lint_also_reads_lines_together(self):
        tpl = dict(E.template('spam_calls'), purpose='ad', visual_text=[])
        plain = 'Scammers buy those lists.'
        tpl['script'] = [{'scene': s, 'say': plain, 'cap': plain} for s in tpl['scenes']]
        tpl['script'][5] = dict(tpl['script'][5], say='We send removal requests for you.', cap='We send removal requests for you.')
        tpl['script'][9] = dict(tpl['script'][9], say='Start with a free scan.', cap='Start with a free scan.')
        found = E.lint_text(tpl['script'], tpl)
        self.assertEqual([f for f in found if f['level'] == 'block' and not f['where'].endswith('(joined)')], [], 'each line alone passes')
        self.assertIn(('script.say (joined)', 'free_removal'), {(f['where'], f['rule']) for f in found if f['level'] == 'block'})
        with patch.object(E, 'template', return_value=tpl), self.assertRaises(Refusal) as ctx:
            self.batch()
        self.assertEqual(ctx.exception.reason, 'text_gate')

    def test_voice_rate_format_and_write_scope_are_checked(self):
        for kw, reason in (({'voice': 'Andrew'}, 'voice'), ({'rate': 40}, 'rate'), ({'formats': ['vertical']}, 'format')):
            with self.assertRaises(Refusal) as ctx:
                self.batch(**kw)
            self.assertEqual(ctx.exception.reason, reason)
        self.assertEqual(read_json(self.batch(rate=-10, formats=['square']) / 'explainer.json')['voice']['rate'], '-10%')
        outside = Path(tempfile.gettempdir()) / f'explainer-outside-{uuid.uuid4().hex}'
        with self.assertRaises(Refusal) as ctx:
            E.new('spam_calls', out=outside)
        self.assertEqual(ctx.exception.reason, 'write_scope')
        self.assertFalse(outside.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows junction')
    def test_a_junction_inside_the_batch_cannot_lead_writes_outside(self):
        import _winapi
        b, spec, tl = self.passed()
        E.verdict(b, 'approve', 'max', 'ok')
        with tempfile.TemporaryDirectory() as outside:
            _winapi.CreateJunction(outside, str(b / 'export'))
            try:
                with self.assertRaises(Refusal) as ctx:
                    E.export(b)
                self.assertEqual(ctx.exception.reason, 'write_scope')
                self.assertEqual(os.listdir(outside), [])
            finally:
                os.rmdir(b / 'export')       # removes the junction, not the target

    # ── voice ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
    def test_voice_is_cached_per_line_and_redone_when_text_or_audio_changes(self):
        b, tts = self.batch(), Voice()
        self.assertEqual(E.voice(b, runner=tts)['voiced'], list(range(10)))
        self.assertEqual(E.voice(b, runner=tts)['voiced'], [])
        edit_spec(b, lambda s: s['script'][3].update(say='Scammers buy those lists.'))
        (b / 'voice' / '05.mp3').write_bytes(b'ID3' + bytes(5000))
        self.assertEqual(E.voice(b, runner=tts)['voiced'], [3, 5])
        self.assertEqual(tts.calls, [list(range(10)), [3, 5]])

    def test_the_voice_must_say_exactly_the_words_in_order(self):
        cases = {'drop one word': lambda ws: [w for w in ws if w != 'is'], 'swap two': lambda ws: [ws[1], ws[0], *ws[2:]],
                 'repeat one': lambda ws: [ws[0], *ws]}
        for name, change in cases.items():
            with self.subTest(name):
                b = self.batch()
                with self.assertRaises(Refusal) as ctx:
                    E.voice(b, runner=Voice(words={1: change}))
                self.assertEqual(ctx.exception.reason, 'voice_mismatch')
                self.assertEqual(E.voice_ready(read_json(b / 'explainer.json'), b)[0], [1], 'the good takes are kept')

    def test_an_old_take_never_stands_in_for_new_words(self):
        b = self.batch()
        E.voice(b, runner=Voice())
        spec = edit_spec(b, lambda s: s['script'][3].update(say=s['script'][3]['say'] + ' Again.'))
        with self.assertRaises(Refusal) as ctx:
            E.voice(b, runner=lambda request, vdir: None)      # the service returned nothing for line 3
        self.assertEqual(ctx.exception.reason, 'voice_failed')
        self.assertEqual(E.voice_ready(spec, b)[0], [3])

    def test_a_dropped_connection_keeps_the_takes_already_made(self):
        b = self.batch()
        with self.assertRaises(Refusal):
            E.voice(b, runner=Voice(fail_at=9))
        tts = Voice()
        self.assertEqual(E.voice(b, runner=tts)['voiced'], [9])
        self.assertEqual(tts.calls, [[9]])

    # ── timeline ─────────────────────────────────────────────────────────────────────────────────────────────────────────
    def test_captions_split_at_sentences_and_fit_the_limit(self):
        text = 'Data broker sites collect your name, address and phone number — from public records, sign-ups and leaks — and sell them as lists.'
        parts = E.chunks(text, 74)
        self.assertTrue(all(len(p) <= 74 for p, _ in parts))
        self.assertEqual(' '.join(p for p, _ in parts), text)
        self.assertEqual([s for _, s in parts], sorted(s for _, s in parts))
        self.assertEqual(len(E.chunks('52 billion robocalls hit U.S. phones last year.', 74)), 1, '«U.S.» does not end a sentence')
        self.assertEqual([p for p, _ in E.chunks('Why do they keep calling you? Because your number is for sale.', 74)],
                         ['Why do they keep calling you?', 'Because your number is for sale.'])

    def test_timeline_follows_voice_durations_and_pacing(self):
        tpl = E.template('spam_calls')
        p, durs = tpl['pacing'], [2.0 + i / 10 for i in range(10)]
        tl = E.build_timeline(tpl['script'], durs, p, 30)
        items = tl['items']
        self.assertEqual(items[0]['start'], p['lead'])
        for k in range(1, 10):
            gap = p['gap_after'].get(str(k - 1), p['gap'])
            self.assertAlmostEqual(items[k]['start'], items[k - 1]['start'] + durs[k - 1] + gap, places=2)
            self.assertEqual(items[k - 1]['scene_end'], items[k]['scene_start'], 'scenes hand over without a hole')
        self.assertAlmostEqual(tl['total'], items[-1]['start'] + durs[-1] + p['tail'], places=2)
        self.assertEqual((items[0]['scene_start'], items[-1]['scene_end']), (0.0, tl['total']))
        for it in items:
            self.assertEqual(it['caps'][0]['start'], it['start'])
            self.assertTrue(all(a['end'] == b['start'] for a, b in zip(it['caps'], it['caps'][1:])))
        with self.assertRaises(Refusal):
            E.build_timeline(tpl['script'], durs[:-1] + [0], p, 30)

    def test_timeline_binds_the_voice_captions_pacing_and_mix(self):
        b = self.batch()
        with self.assertRaises(Refusal) as ctx:
            E.timeline(b, probe=probe_len, runner=runner)
        self.assertEqual(ctx.exception.reason, 'voice_stale')
        E.voice(b, runner=Voice())
        tl = E.timeline(b, probe=probe_len, runner=runner)
        spec = read_json(b / 'explainer.json')
        self.assertEqual(E.current_timeline(spec, b), tl)
        wav = (b / 'voice.wav').read_bytes()
        changes = {'voice.wav': lambda: (b / 'voice.wav').write_bytes(b'changed'),
                   'caption': lambda: edit_spec(b, lambda s: s['script'][0].update(cap='52 billion robocalls last year.')),
                   'pacing': lambda: edit_spec(b, lambda s: s['pacing'].update(tail=1.0))}
        for name, change in changes.items():
            with self.subTest(name):
                saved = read_json(b / 'explainer.json')
                change()
                with self.assertRaises(Refusal) as ctx:
                    E.current_timeline(read_json(b / 'explainer.json'), b)
                self.assertEqual(ctx.exception.reason, 'timeline_stale')
                write_json(b / 'explainer.json', saved)
                (b / 'voice.wav').write_bytes(wav)
        self.assertEqual(E.current_timeline(spec, b), tl)
        with patch.dict(E.MIX, {'version': E.MIX['version'] + 1}), self.assertRaises(Refusal):
            E.current_timeline(spec, b)                   # a new mix re-mixes and so re-renders

    # ── render ───────────────────────────────────────────────────────────────────────────────────────────────────────────
    def test_render_captures_every_frame_checks_captions_and_caches(self):
        b = self.built()
        spec, tl = read_json(b / 'explainer.json'), read_json(b / 'timeline.json')
        for fmt in ('wide', 'square'):
            report = read_json(b / 'render' / f'{fmt}.json')
            self.assertEqual(report['frames'], round(tl['total'] * 30))
            self.assertEqual(len(report['captions']), sum(len(it['caps']) for it in tl['items']))
            self.assertTrue(all(c['ok'] for c in report['captions']))
            self.assertTrue((b / f'explainer-{fmt}.mp4').is_file() and (b / f'poster-{fmt}.jpg').is_file())
            self.assertFalse((b / 'render' / f'{fmt}-silent.mp4').exists())
        self.assertEqual([e.stdin.frames for e in Encoder.made], [round(tl['total'] * 30)] * 2)
        self.assertEqual([p.loaded for p in States.pages], ['wide', 'square'])
        self.assertEqual(E.render(b, states=States, runner=runner, encoder=Encoder), {'wide': 'cached', 'square': 'cached'})
        self.assertEqual(E.render(b, ['square'], force=True, states=States, runner=runner, encoder=Encoder), {'square': 'rendered'})
        self.assertTrue(E.rendered(spec, b, tl, 'wide')[0])
        with patch.object(R, 'RENDER_VERSION', R.RENDER_VERSION + 1):
            self.assertFalse(E.rendered(spec, b, tl, 'wide')[0], 'a new capture or caption check renders again')

    def test_a_clipped_caption_fails_its_check(self):
        tpl = E.template('spam_calls')
        Page.clipped = {E.chunks(tpl['script'][2]['cap'], tpl['pacing']['cap_max'])[0][0]}
        b = self.built()
        bad = [c for c in read_json(b / 'render' / 'wide.json')['captions'] if not c['ok']]
        self.assertEqual([(c['scene'], c['fits']) for c in bad], [('brokers', False)])

    def test_a_dead_or_stuck_encoder_stops_with_its_log(self):
        b = self.batch()
        E.voice(b, runner=Voice())
        E.timeline(b, probe=probe_len, runner=runner)
        for flag, why in (('broken', 'BrokenPipeError'), ('hang', 'timeout')):
            with self.subTest(flag):
                setattr(Encoder, flag, True)
                try:
                    with self.assertRaises(Refusal) as ctx:
                        E.render(b, ['wide'], states=States, runner=runner, encoder=Encoder, timeout_s=.3)
                finally:
                    setattr(Encoder, flag, False)
                self.assertEqual(ctx.exception.reason, 'render_failed')
                self.assertIn(why, str(ctx.exception))
                self.assertIn('wide-ffmpeg.log', str(ctx.exception))
        self.assertFalse((b / 'explainer-wide.mp4').exists())

    def test_a_missing_browser_is_a_refusal_not_a_traceback(self):
        b = self.batch()
        E.voice(b, runner=Voice())
        E.timeline(b, probe=probe_len, runner=runner)

        class NoPlaywright:
            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                raise ImportError("No module named 'playwright'")
        with patch('anim_render.ChromiumStates', NoPlaywright), self.assertRaises(Refusal) as ctx:
            E.preview(b, 'wide', [1.0])
        self.assertEqual(ctx.exception.reason, 'browser')

    def test_a_changed_template_refuses_old_batches(self):
        b, spec, tl = self.passed()
        with patch.object(E, 'template_sha', return_value='other'):
            for call in (lambda: E.render(b, states=States, runner=runner, encoder=Encoder), lambda: E.qa(b, poster=poster_ok(spec)),
                         lambda: E.export(b)):
                with self.assertRaises(Refusal) as ctx:
                    call()
                self.assertEqual(ctx.exception.reason, 'template_changed')

    # ── QA, verdict, export ──────────────────────────────────────────────────────────────────────────────────────────────
    def test_qa_passes_good_files_and_names_each_failure(self):
        b, spec, tl = self.passed()
        result = read_json(b / 'qa.json')
        self.assertIn('site_count', result['formats']['wide']['text']['detail'])
        report = read_json(b / 'render' / 'wide.json')
        info = good_probe(spec, tl)(b / 'explainer-wide.mp4')
        info['streams'][0]['width'] = 1080
        bad = dict(report, captions=[dict(c, ok=False, got='') if k == 3 else c for k, c in enumerate(report['captions'])])
        got = E.evaluate(spec, tl, 'wide', info, bad, {'input_i': '-23.0', 'input_tp': '-0.2'}, {'ok': True, 'size': [1280, 720]})
        self.assertEqual({k for k, c in got.items() if c['status'] == 'FAIL'}, {'technical', 'audio', 'captions'})
        ad = dict(spec, purpose='ad')
        self.assertEqual(E.evaluate(ad, tl, 'wide', good_probe(spec, tl)(b / 'explainer-wide.mp4'), report, loud_ok(None),
                                    {'ok': True, 'size': [1280, 720]})['text']['status'], 'FAIL')
        for value, status in (('tv', 'PASS'), ('pc', 'FAIL'), (None, 'FAIL'), ('unknown', 'FAIL')):
            info = good_probe(spec, tl)(b / 'explainer-wide.mp4')
            info['streams'][0]['color_range'] = value
            self.assertEqual(E.evaluate(spec, tl, 'wide', info, report, loud_ok(None), {'ok': True, 'size': [1280, 720]})['technical']['status'],
                             status, value)

    def test_a_poster_must_be_a_jpeg(self):
        png = self.root / 'poster-wide.jpg'
        png.write_bytes(b'\x89PNG\r\n\x1a\n' + bytes(100))
        self.assertFalse(E.poster_info(png)['ok'])
        self.assertFalse(E.poster_info(self.root / 'missing.jpg')['ok'])

    def test_verdict_and_export_bind_to_the_current_files(self):
        b, spec, tl = self.passed()
        with self.assertRaises(Refusal) as ctx:
            E.export(b)
        self.assertEqual(ctx.exception.reason, 'approval_required')
        for reviewer in ('claude', 'Codex agent', ' '):
            with self.assertRaises(Refusal):
                E.verdict(b, 'approve', reviewer, 'ok')
        E.verdict(b, 'approve', 'max', 'Max 30.10: «отлично»')
        dest = E.export(b)
        self.assertEqual(sorted(p.name for p in dest.iterdir()),
                         ['explainer-poster-sq.jpg', 'explainer-poster.jpg', 'explainer-sq.mp4', 'explainer.mp4', 'manifest.json'])
        self.assertEqual((dest / 'explainer.mp4').read_bytes(), (b / 'explainer-wide.mp4').read_bytes())
        with patch.object(E, 'QA_VERSION', E.QA_VERSION + 1), self.assertRaises(Refusal) as ctx:
            E.export(b)
        self.assertEqual(ctx.exception.reason, 'qa_required', 'a changed check needs a fresh QA')
        Encoder.content = b'new frames'
        E.render(b, ['wide'], force=True, states=States, runner=runner, encoder=Encoder)
        with self.assertRaises(Refusal) as ctx:
            E.export(b)
        self.assertEqual(ctx.exception.reason, 'qa_required', 'a re-render voids QA and the approval')
        self.assertIn('stale', E.status(b)['verdict'])

    def test_make_runs_every_step_and_reports_failures(self):
        b = self.batch()
        spec = read_json(b / 'explainer.json')
        fakes = dict(tts=Voice(), probe=probe_len, runner=runner, states=States, encoder=Encoder, loud=loud_ok, poster=poster_ok(spec))
        first = E.make(b, ff=lambda p: {'streams': []}, **fakes)
        self.assertEqual((first['qa'], first['render']), ('FAIL', {'wide': 'rendered', 'square': 'rendered'}))
        self.assertEqual(first['failed']['wide'], ['technical', 'sync'])
        again = E.make(b, ff=good_probe(spec, read_json(b / 'timeline.json')), **fakes)
        self.assertEqual((again['qa'], again['voice']['voiced'], again['render']), ('PASS', [], {'wide': 'cached', 'square': 'cached'}))
        self.assertEqual(len(Encoder.made), 2, 'nothing changed, nothing rendered again')

    # ── CLI ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
    def test_cli_lists_templates_and_refuses_a_foreign_folder(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(F.main(['explainer', 'capabilities', '--json']), 0)
        caps = json.loads(out.getvalue())
        self.assertEqual((caps['credits'], caps['templates'][0]['id']), (0, 'spam_calls'))
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            self.assertEqual(F.main(['explainer', 'status', '--batch', str(self.root)]), 3)
        self.assertIn('not_a_batch', err.getvalue())

    def test_a_second_writer_on_the_same_batch_fails_fast(self):
        from core import state_lock
        b, err = self.built(), io.StringIO()
        with state_lock(b), redirect_stderr(err), redirect_stdout(io.StringIO()):
            self.assertEqual(F.main(['explainer', 'verdict', '--batch', str(b), '--v', 'approve', '--reviewer', 'max', '--evidence', 'ok']), 4)
        self.assertIn('locked', err.getvalue())
        self.assertFalse((b / 'verdict.json').exists())


@unittest.skipUnless(os.environ.get('FACTORY_TEST_FFMPEG') == '1' and shutil.which('ffmpeg'), 'real ffmpeg: set FACTORY_TEST_FFMPEG=1')
class FfmpegExplainerTests(Base):
    def test_the_poster_check_decodes_the_whole_jpeg(self):
        good = self.root / 'poster-wide.jpg'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1280x720', '-frames:v', '1', str(good)], check=True)
        self.assertEqual(E.poster_info(good), {'ok': True, 'size': [1280, 720], 'why': None})
        data = good.read_bytes()
        broken = self.root / 'poster-square.jpg'
        broken.write_bytes(data[:len(data) // 2] + b'\xff\xd9')     # half the picture, then an end marker: headers still look fine
        self.assertFalse(E.poster_info(broken)['ok'])


@unittest.skipUnless(os.environ.get('FACTORY_TEST_LIVE') == '1', 'live Chromium: set FACTORY_TEST_LIVE=1')
class LiveExplainerTests(Base):
    def test_real_template_draws_frames_and_shows_every_caption(self):
        from imagecheck import read_dimensions
        b = self.batch()
        E.voice(b, runner=Voice())
        tl = E.timeline(b, probe=probe_len, runner=runner)
        spec = read_json(b / 'explainer.json')
        for fmt in ('wide', 'square'):
            size = spec['sizes'][fmt]
            with R.chromium(b) as st:
                page = R.open_page(st, E.TEMPLATES / 'spam_calls', size, tl, fmt)
                rows = R.caption_checks(page, tl)
                # a caption that cannot wrap must fail the real geometry check
                clipped = page.evaluate("() => { const c = TL.items[0].caps[0]; c.text = 'x'.repeat(400); return probe((c.start + c.end) / 2).cap_fits; }")
            self.assertTrue(rows and all(r['ok'] for r in rows), [r for r in rows if not r['ok']][:3])
            self.assertIs(clipped, False)
            files = E.preview(b, fmt, [0.5, tl['total'] / 2, tl['total'] - .5])
            self.assertEqual([read_dimensions(f) for f in files], [(size['width'], size['height'])] * 3)
        shutil.rmtree(b / 'scratch', ignore_errors=True)    # Chromium profile; Windows may keep a handle a moment longer


if __name__ == '__main__':
    unittest.main()
