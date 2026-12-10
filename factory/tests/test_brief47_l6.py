"""Wave 47: lesson 6 (emotional hook UGC video) — catalog card, first frame, actual-frame QC, video prompt, send-time gates, video
QC, caption and human verdict. Offline (fake critic, extractor, OCR, ASR, prober); LiveCaption burns a real caption with ffmpeg and
reads it with Windows OCR (skipped without them or with FACTORY_SKIP_LIVE=1)."""
from copy import deepcopy
import os
import shutil
import subprocess
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests.test_brief30 import write_png
from core import read_json
from prompt_builder import load_presets
import emotion_hook as E

FACTS = dict(emotion='breakdown', intensity='high', face_size='closeup', perspective='selfie', setting='domestic', people='one',
             readable_text=False, product_screen=False, scene_match=True, hands_match=True)
VFACTS = dict(emotion_at_start='breakdown', intensity_at_start='high', consequence_visible=True, ending='calm', readable_text=False,
              product_screen=False, single_shot=True, same_room=True, same_hero=True, extra_people=False, speaker='nobody')
MEDIA = dict(duration=10.0, width=720, height=1280, audio=True)


def critic(**changes):
    return lambda prompt, images, state, model=None: dict(facts=dict(FACTS, **changes))


def vcritic(**changes):
    return lambda prompt, images, state, model=None: dict(facts=dict(VFACTS, **changes))


def timed_words(card):
    """Words as a real take says them: each line paced evenly inside its speech span of the card, with start and end times."""
    out = []
    for key, text in (('context', ' '.join(card['lines']['context'])), ('final', card['lines']['message'] + ' ' + card['lines']['resolution'])):
        lo, hi = card['speech_spans'][key]
        ws = text.split()
        step = (hi - lo) / len(ws)
        out += [dict(w=w, s=round(lo + i * step, 3), e=round(lo + i * step + 0.85 * step, 3)) for i, w in enumerate(ws)]
    return out


class Brief47L6(Base):
    def setUp(self):
        super().setUp()
        self.p = load_presets()
        self.img = self.root / 'frame.png'
        write_png(self.img, 720, 1280)

    def card(self, **kw):
        args = dict(angle='spam_calls', emotion='breakdown', perspective='first_person', speech='none', ending='calm', duration=10)
        args.update(kw)
        return E.lock(**args)

    def talk(self, perspective='first_person'):
        start = E.start('scammers')['lines'][perspective]
        return self.card(angle='scammers', emotion='crying', perspective=perspective, speech='speech', ending='decision',
                         context=[start[0]['id']], message=start[1]['id'], resolution='Take the free check')

    def frames(self, video, dest):
        out = []
        for i in range(7):
            path = Path(dest) / f'frame-{i}.png'
            write_png(path, 72, 128)
            out.append(path)
        return out

    def samples(self, video, dest, duration=10.0):
        out = []
        for i in range(int(duration / 0.5)):
            path = Path(dest) / f'ocr-{i:03d}.png'
            write_png(path, 72, 128)
            out.append(dict(second=i * 0.5, path=path))
        return out

    def timed(self, card):
        return timed_words(card)

    def vqc(self, card, runner, words=(), media=MEDIA, reader=lambda p: [], video=None):
        video = video or self.root / 'clip.mp4'
        if not video.exists():
            video.write_bytes(b'not decoded: frames come from the injected extractor')
        asr = {'words': [w if isinstance(w, dict) else dict(w=w, s=round(2.2 + i * 0.3, 2), e=round(2.4 + i * 0.3, 2)) for i, w in enumerate(words)]}
        return E.video_qc(card, video, self.state, runner=runner, extractor=self.frames, reader=reader, transcriber=lambda v: asr,
                          prober=lambda v: media, ocr_sampler=lambda v, d: self.samples(v, d, media['duration']))

    def test_catalog_is_pinned_and_offers_the_five_emotions_both_deliveries_and_both_branches(self):
        'L6.1 L6.2 L6.3'
        cat = E.catalog()
        self.assertEqual(sorted(cat['emotions']), ['anger', 'breakdown', 'crying', 'joy', 'relief_laugh'])
        offered = {e for a in cat['situations'] for e in E.start(a)['emotions']}
        self.assertEqual(offered, set(cat['emotions']))
        options = E.start('scammers')
        self.assertEqual(sorted(options['perspectives']), ['first_person', 'third_person'])
        self.assertEqual(sorted(options['speech']), ['none', 'speech'])
        with self.assertRaises(ValueError):
            self.card(angle='scammers', emotion='joy', ending='calm')            # a positive emotion ends only in a decision
        with self.assertRaises(ValueError):
            self.card(emotion='joy')                                               # joy does not fit the spam-call situation
        edited = dict(read_json(E.CATALOG))
        edited['staging'] = edited['staging'] + ', the hero is a real customer'
        tmp = self.root / 'emotion_hooks.json'
        import json
        tmp.write_text(json.dumps(edited), encoding='utf-8')
        with patch.object(E, 'CATALOG', tmp):
            with self.assertRaises(ValueError):
                E.catalog()                                                         # an edited catalog never becomes generator prose
        self.assertTrue(E.catalog_findings(edited))

    def test_beats_open_with_the_emotion_then_consequence_then_final_point(self):
        'L6.4 L6.7 L6.8'
        card = self.card()
        self.assertEqual([b['role'] for b in card['beats']], ['hook', 'consequence', 'final', 'hold'])
        self.assertLessEqual(card['beats'][0]['end'], 2)
        self.assertIn(E.catalog()['situations']['spam_calls']['consequences']['breakdown'], card['beats'][1]['action'])
        self.assertEqual(card['beats'][2]['action'], E.catalog()['endings']['calm']['action'])
        self.assertIn('the other hand', card['body'])                              # a selfie keeps one hand on the phone
        self.assertNotIn('the other hand', self.card(perspective='third_person')['body'])

    def test_speech_lines_are_bank_strings_in_their_role_and_delivery(self):
        'L6.5 L6.2 L6.3'
        start = E.start('scammers')
        card = self.talk()
        self.assertEqual(E.spoken(card)[-1], 'Take the free check')
        self.assertTrue(all(E.FIRST.search(t) is None for t in [h['text'] for h in start['lines']['third_person']]))
        self.assertTrue(all('free' not in h['text'].lower() for k in start['lines'] for h in start['lines'][k]))
        free = next(h for h in self.p['hooks'] if h['angle'] == 'spam_calls' and 'free' in h['text'].lower() and h.get('use', True))
        with self.assertRaises(ValueError):
            self.card(caption=free['id'])                                          # "free" only in the closing CTA
        mine = next(h['id'] for h in start['lines']['first_person'] if E.FIRST.search(h['text']))
        third = start['lines']['third_person']
        with self.assertRaises(ValueError):
            self.card(angle='scammers', emotion='crying', perspective='third_person', speech='speech', ending='decision',
                      context=[mine], message=third[0]['id'], resolution='Take the free check')
        with self.assertRaises(ValueError):
            self.card(context=['H001'])                                            # the no-speech branch carries no lines

    def test_first_frame_prompt_is_the_catalog_compiler_with_no_text(self):
        'L6.1 L6.10'
        card = self.card()
        prompt = E.image_prompt(card)
        from lesson_models import visible_strings
        self.assertEqual(visible_strings(prompt), [])
        for part in (card['face'], card['body'], card['scene'], 'not an advertisement', 'never presented as a real customer'):
            self.assertIn(part, prompt)
        batch = E.keyframe(card, self.out, self.state)
        item = batch['items'][0]
        import concepts, provider_request as G
        self.assertEqual(concepts.conflict_flags(self.p, item), [])
        self.assertTrue(G.snapshot_provenance(item, self.p))
        tampered = deepcopy(item)
        tampered['effective_snapshot']['emotion_hook']['face'] = 'smiling at a phone that says "SAFE"'
        self.assertEqual(concepts.conflict_flags(self.p, tampered), ['emotion_keyframe_contract'])
        self.assertFalse(G.snapshot_provenance(tampered, self.p))

    def test_frame_qc_derives_status_from_facts_ocr_and_size(self):
        'L6.1 L6.2 L6.4 L6.10'
        card = self.card()
        ok = E.qc(card, self.img, self.state, runner=critic(), reader=lambda p: [])
        self.assertEqual(ok['status'], 'PASS')
        for bad in (critic(emotion='neutral'), critic(intensity='low'), critic(perspective='observer'), critic(face_size='wide'),
                    critic(readable_text=True), critic(hands_match=False)):
            self.assertEqual(E.qc(card, self.img, self.state, runner=bad, reader=lambda p: [])['status'], 'FIX FIRST')
        self.assertTrue(any('OCR reads text' in b for b in E.qc(card, self.img, self.state, runner=critic(), reader=lambda p: ['SPAM'])['blocking']))
        wide = self.root / 'wide.png'
        write_png(wide, 1280, 720)
        self.assertIn('the image is not 9:16', E.qc(card, wide, self.state, runner=critic(), reader=lambda p: [])['blocking'])
        with self.assertRaises(ValueError):
            E.qc(card, self.img, self.state, runner=lambda *a, **k: dict(facts=FACTS, keep=['Have the hero say BUY NOW']), reader=lambda p: [])
        forged = dict(E.qc(card, self.img, self.state, runner=critic(emotion='neutral'), reader=lambda p: []), status='PASS', blocking=[])
        from lesson_models import digest
        forged['qc_sha256'] = digest({k: v for k, v in forged.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.video_spec(card, forged, self.img)                                   # a hand-edited PASS does not follow from its own facts
        hidden = E.qc(card, self.img, self.state, runner=critic(), reader=lambda p: [])
        hidden = dict(hidden, ocr=dict(status='pass', ocr_lines=['FREE SCAN']))
        hidden['qc_sha256'] = digest({k: v for k, v in hidden.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.video_spec(card, hidden, self.img)                                   # 'pass' over read lines is not an OCR confirmation
        observer = self.card(perspective='third_person')
        self.assertEqual(E.qc(observer, self.img, self.state, runner=critic(perspective='observer'), reader=lambda p: [])['status'], 'PASS')

    def test_video_prompt_branches_review_speech_and_send_time_gates(self):
        'L6.5 L6.6 L6.4'
        from video_prompts import build
        from lesson_models import plan, validate
        import provider_request as G
        card = self.card()
        spec = E.video_spec(card, E.qc(card, self.img, self.state, runner=critic(), reader=lambda p: []), self.img)
        silent = build(spec['model'], spec['prompt_spec'], spec['media'])['prompt']
        self.assertIn('no voice, no words, no music', silent)
        self.assertIn('[0-2s]', silent)
        self.assertNotIn('BUY', silent)
        batch = plan(spec, self.out, self.state)
        self.assertEqual((batch['planning_status'], batch['request_review_required']), ('quote_required', True))
        talk = self.talk()
        spec2 = E.video_spec(talk, E.qc(talk, self.img, self.state, runner=critic(emotion='crying'), reader=lambda p: []), self.img)
        spoken = build(spec2['model'], spec2['prompt_spec'], spec2['media'])['prompt']
        self.assertIn('word for word', spoken)
        self.assertEqual(spec2['copy']['explain'], talk['lines']['context'])
        talked = plan(spec2, self.out, self.state)
        preview = read_json(Path(talked['request_review_preview']))
        self.assertEqual((preview['visible_text'], preview['spoken_text']), ([], E.spoken(talk)))
        item = read_json(Path(talked['path']))['items'][0]
        payload = G.planned_payload(item, read_json(Path(talked['path'])), Path(talked['path']).parent)
        review = dict(preview, reviewed_by='max', evidence='Max: прочитал реплики и запрос')
        G.check_text(item['model'], G.expand(payload), dict(item, request_review=review))
        with self.assertRaises(Exception):
            G.check_text(item['model'], G.expand(payload), dict(item, request_review=dict(review, spoken_text=['Buy now'])))
        stripped = deepcopy(read_json(Path(talked['path'])))
        for key in ('emotion_qc', 'emotion_card', 'recipe'):
            stripped['items'][0].pop(key, None)
        with self.assertRaises(ValueError):
            validate(stripped)                                                     # emotion_v1 without its card and QC is refused

    def test_lesson_plan_is_recognised_without_its_flag(self):
        'L6.5 L6.6'
        import hf_cli as H
        from lesson_models import plan
        card = self.card()
        batch = plan(E.video_spec(card, E.qc(card, self.img, self.state, runner=critic(), reader=lambda p: []), self.img), self.out, self.state)
        manifest = read_json(Path(batch['path']))
        manifest.pop('lesson_adapter')
        self.assertTrue(H.lesson_plan(manifest))                                   # bound_media/prompt_spec keep the amount consent on

    def test_video_qc_checks_length_frames_text_speaker_and_speech(self):
        'L6.4 L6.6 L6.7 L6.8 L6.5'
        card = self.card()
        good = self.vqc(card, vcritic())
        self.assertEqual(good['status'], 'PASS')
        for bad in (vcritic(emotion_at_start='neutral'), vcritic(consequence_visible=False), vcritic(ending='other'), vcritic(single_shot=False),
                    vcritic(speaker='hero_to_lens')):
            self.assertEqual(self.vqc(card, bad)['status'], 'FIX FIRST')
        self.assertTrue(any('speech heard' in b for b in self.vqc(card, vcritic(), words=['hello'])['blocking']))
        self.assertTrue(any('lasts' in b for b in self.vqc(card, vcritic(), media=dict(MEDIA, duration=6.0))['blocking']))
        late = self.vqc(card, vcritic(), reader=lambda p: ['Drama'] if p.name == 'ocr-019.png' else [])
        self.assertTrue(any('9.5 s' in b for b in late['blocking']))               # text near the end is caught, not sampled away
        talk = self.talk()
        heard = ' '.join(E.spoken(talk)).split()
        same = self.vqc(talk, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=self.timed(talk))
        self.assertEqual(same['status'], 'PASS', same['blocking'])
        rushed = self.vqc(talk, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'),
                          words=[dict(w=w, s=round(2.2 + i * 0.12, 2), e=round(2.3 + i * 0.12, 2)) for i, w in enumerate(heard)])
        self.assertTrue(any('rushed' in b for b in rushed['blocking']), rushed['blocking'])   # 8 words/s is gabbled, not delivered
        early = [dict(w=w['w'], s=round(2.2 + i * 0.4, 2), e=round(2.5 + i * 0.4, 2)) for i, w in enumerate(self.timed(talk))]
        talk15 = self.card(angle='scammers', emotion='crying', perspective='first_person', speech='speech', ending='decision', duration=15,
                           context=talk['lines']['context_ids'], message=talk['lines']['message_id'], resolution='Take the free check')
        relaxed = self.vqc(talk15, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=early,
                           media=dict(MEDIA, duration=15.0))
        self.assertEqual(relaxed['status'], 'PASS', relaxed['blocking'])          # a natural 2.5 words/s take that ends early on a 15 s card
        for stamp in (dict(s=2.2, e=2.2), dict(s=2.2, e=4.2)):                     # zero-length or all-overlapping word times
            fake = [dict(w=w['w'], **stamp) for w in early]
            bad = self.vqc(talk15, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=fake,
                           media=dict(MEDIA, duration=15.0))
            self.assertEqual(bad['status'], 'FIX FIRST', stamp)
        late = [dict(w, s=w['s'] + 0.6 * i / len(self.timed(talk)), e=w['e'] + 8) if i == len(self.timed(talk)) - 1 else w
                for i, w in enumerate(self.timed(talk))]
        overrun = self.vqc(talk, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=late)
        self.assertTrue(any('ASR timing outside the clip' in b for b in overrun['blocking']), overrun['blocking'])   # speech past the end
        from lesson_models import digest
        thin = dict(same, ocr=[dict(same['ocr'][0], second=999)])
        thin['qc_sha256'] = digest({k: v for k, v in thin.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.validate_video_qc(talk, thin, same['video_sha256'])                  # one OCR sample is not coverage of the clip
        with self.assertRaises(ValueError):
            E.lock('scammers', 'crying', 'first_person', 'speech', 'decision', duration=8, context=[x['id'] for x in E.start('scammers')['lines']['first_person'][:2]],
                   message=E.start('scammers')['lines']['first_person'][2]['id'], resolution='Take the free check')   # too many words for 8 s
        swapped = [dict(w, w='protection') if w['w'] == 'check' else w for w in self.timed(talk)]
        changed = self.vqc(talk, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=swapped)
        self.assertTrue(any('closing CTA' in b for b in changed['blocking']))      # one changed promise word is not within WER tolerance
        mute = self.vqc(talk, vcritic(emotion_at_start='crying', ending='decision', speaker='hero_to_lens'), words=heard, media=dict(MEDIA, audio=False))
        self.assertTrue(any('no audio track' in b for b in mute['blocking']))
        self.assertEqual(mute['asr_words'], [])                                    # no audio: nothing transcribed, nothing invented
        from lesson_models import digest
        edited = dict(same, ocr=[dict(same['ocr'][0], status='pass', ocr_lines=['SPAM'])] + same['ocr'][1:])
        edited['qc_sha256'] = digest({k: v for k, v in edited.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.validate_video_qc(talk, edited, same['video_sha256'])                # a 'pass' over read text does not survive re-derivation

    def test_a_video_qc_made_before_wave_49_still_validates(self):
        'L6.6'
        card = self.card()
        good = self.vqc(card, vcritic())
        from lesson_models import digest
        old = dict(good, facts={k: v for k, v in good['facts'].items() if k != 'same_room'})
        old['qc_sha256'] = digest({k: v for k, v in old.items() if k != 'qc_sha256'})
        self.assertTrue(E.validate_video_qc(card, old, good['video_sha256']))      # old single_shot already meant "no change of room"
        cut = dict(old, facts=dict(old['facts'], single_shot=False))
        cut['qc_sha256'] = digest({k: v for k, v in cut.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.validate_video_qc(card, cut, good['video_sha256'])

    def test_caption_needs_the_source_qc_and_reads_back_exactly(self):
        'L6.9'
        start = E.start('spam_calls')
        card = self.card(caption=start['captions']['first_person'][0]['id'])
        video = self.root / 'clip.mp4'
        video.write_bytes(b'source clip')
        qc_ok = self.vqc(card, vcritic(), video=video)

        def runner(folder, command):
            shutil.copyfile(video, Path(folder) / command[-1])
            self.assertIn('textfile=caption.txt', ' '.join(command))
        import creative_control.tixu_zoom as T
        with patch.object(T, 'tool', lambda n: n):
            with self.assertRaises(ValueError):
                E.caption(card, video, self.state, dict(qc_ok, status='FIX FIRST'), runner=runner, prober=lambda v: MEDIA)
            result = E.caption(card, video, self.state, qc_ok, runner=runner, prober=lambda v: MEDIA)
        text = card['caption']['text']
        wrapped = (Path(result['video']).parent / 'caption.txt').read_text(encoding='utf-8')
        self.assertEqual(wrapped.replace('\n', ' '), text)
        qc = E.caption_qc(card, result, self.state, extractor=self.frames, reader=lambda p: [text])
        self.assertEqual(qc['status'], 'PASS')
        self.assertEqual(E.caption_qc(card, result, self.state, extractor=self.frames, reader=lambda p: [text, 'Драматизация'])['status'], 'FIX FIRST')
        with self.assertRaises(ValueError):
            E.verdict(card, Path(result['video']), qc_ok, self.state, 'approve', 'Claude', 'auto', qc)
        from lesson_models import digest
        bad = E.caption_qc(card, result, self.state, extractor=self.frames, reader=lambda p: [text, 'Драматизация'])
        bad = dict(bad, status='PASS', frames=[dict(f, status='PASS') for f in bad['frames']])
        bad['qc_sha256'] = digest({k: v for k, v in bad.items() if k != 'qc_sha256'})
        with self.assertRaises(ValueError):
            E.verdict(card, Path(result['video']), qc_ok, self.state, 'approve', 'Polina', 'ok', bad)   # status re-derived from what OCR read
        stranger = self.root / 'other.mp4'
        stranger.write_bytes(b'a clip nobody captioned here')
        from lesson_models import sha as file_sha
        fake = dict(result, video=str(stranger), sha256=file_sha(stranger))
        with self.assertRaises(ValueError):
            E.caption_qc(card, fake, self.state, extractor=self.frames, reader=lambda p: [text])   # no recorded overlay for this file
        verdict = E.verdict(card, Path(result['video']), qc_ok, self.state, 'approve', 'Polina', 'natural crying, structure clear', qc)
        self.assertEqual(verdict['video_sha256'], result['sha256'])


@unittest.skipIf(os.name != 'nt' or os.environ.get('FACTORY_SKIP_LIVE') == '1' or not shutil.which('ffmpeg'), 'ffmpeg + Windows OCR only')
class LiveCaption(Base):
    def test_real_caption_burned_by_ffmpeg_is_read_back_by_ocr(self):
        'L6.9'
        card = E.lock('scammers', 'crying', 'first_person', 'none', 'calm', duration=10, caption=E.start('scammers')['captions']['first_person'][0]['id'])
        video = self.root / 'clip.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x8a7a6a:s=720x1280:d=10', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(video)], check=True)
        from factory.tests.test_brief47_l6 import vcritic
        qc = E.video_qc(card, video, self.state, runner=vcritic(emotion_at_start='crying'))   # real frames, real OCR, real probe; critic faked
        self.assertEqual(qc['status'], 'PASS', qc['blocking'])
        result = E.caption(card, video, self.state, qc)
        check = E.caption_qc(card, result, self.state)
        self.assertEqual(check['status'], 'PASS', check)


if __name__ == '__main__':
    unittest.main()
