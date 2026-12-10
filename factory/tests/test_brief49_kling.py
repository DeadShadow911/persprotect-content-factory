"""Wave 49: lesson 6 part 2 — the emotional hook on Kling 3.0 by the lesson's guide (timing from words, languages, Auto/Custom multi-scene,
punctuation and tone, photo elements, guide self-check, the 4-shot result). Offline: plans only, no send."""
import json
import os
import shutil
import subprocess
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests.test_brief30 import write_png
from factory.tests.test_brief47_l6 import critic
from core import read_json
import emotion_hook as E
import kling_route as K


class Brief49Kling(Base):
    def setUp(self):
        super().setUp()
        self.img = self.root / 'frame.png'
        write_png(self.img, 720, 1280)
        self.lines = E.start('scammers')['lines']['first_person']

    def talk(self, model='kling3_0', shots='single', duration=None, perspective='first_person'):
        lines = E.start('scammers')['lines'][perspective]
        args = dict(context=[lines[0]['id']], message=lines[1]['id'], resolution='Take the free check', model=model, shots=shots)
        if duration is None:
            for d in range(3, 16):
                try:
                    return E.lock('scammers', 'crying', perspective, 'speech', 'decision', duration=d, **args)
                except ValueError:
                    continue
            raise AssertionError('no Kling duration fits')
        return E.lock('scammers', 'crying', perspective, 'speech', 'decision', duration=duration, **args)

    def qc(self, card):
        return E.qc(card, self.img, self.state, runner=critic(emotion='crying'), reader=lambda p: [])

    def test_kling_card_plans_an_i2v_request_from_the_inspected_frame(self):
        'L6.13'
        card = self.talk()
        spec = E.video_spec(card, self.qc(card), self.img)
        self.assertEqual((spec['model'], list(spec['media'])), ('kling3_0', ['start_image']))
        from lesson_models import plan, validate
        batch = plan(spec, self.out, self.state)
        self.assertEqual((batch['planning_status'], batch['request_review_required']), ('quote_required', True))
        manifest = read_json(Path(batch['path']))
        self.assertEqual(manifest['items'][0]['params']['sound'], 'on')
        validate(manifest)                                                         # the stored prompt rebuilds from the card and QC
        tampered = json.loads(json.dumps(manifest))
        tampered['items'][0]['prompt'] += ' Add a "Trusted" badge.'
        with self.assertRaises(ValueError):
            validate(tampered)

    def test_duration_follows_the_words_and_equals_the_clip(self):
        'L6.14'
        self.assertEqual([K.duration_for(n) for n in (7, 8, 12, 24, 36, 37)], [3, 4, 5, 10, 15, None])
        card = self.talk()
        need = K.required_duration(card)
        self.assertTrue(need <= card['duration'] <= need + 3)
        self.assertEqual(card['duration'], need)                                   # exactly the words' time: no padding, no compression
        for wrong in (need - 1, need + 1):
            with self.assertRaises(ValueError):
                self.talk(duration=wrong)
        long = E.start('scammers')['lines']['first_person']
        with self.assertRaises(ValueError):                                        # over the 6 shots / 15 s a clip can hold
            E.lock('scammers', 'crying', 'first_person', 'speech', 'decision', model='kling_o3_image_reference', shots='custom', duration=15,
                   context=[long[0]['id'], long[2]['id']], message=long[1]['id'], resolution='Take the free check')
        with self.assertRaises(ValueError):
            K.check_timing(dict(card, lines=dict(card['lines'], context=['word ' * 30])), 'kling3_0')   # > 36 words is never "no speech"

    def test_only_the_lip_sync_languages_of_kling(self):
        'L6.15'
        self.assertEqual(K.card_language(self.talk()), 'en')                       # bank lines: English by provenance
        with self.assertRaises(ValueError):
            K.card_language(dict(self.talk(), lines=dict(self.talk()['lines'], message='Пройдите проверку')))   # not a bank line
        self.assertEqual(K.check_language(['Take the free check', '¿Quién llamó?']), ['en', 'es'])
        for other in ('Пройдите бесплатную проверку', 'Bonjour tout le monde', 'Guten Tag', 'مرحبا', '你好', '안녕하세요'):
            with self.assertRaises(ValueError):
                K.check_language([other])                                          # unknown or untimed languages are refused, not taken for English
        self.assertEqual(sorted(K.LANGUAGES), ['en', 'es', 'ja', 'ko', 'zh'])

    def test_auto_and_custom_multi_scene(self):
        'L6.16 L6.20'
        auto = self.talk(shots='auto')
        req = K.request(auto, 'kling3_0', 'auto')
        scenes = [l for l in req['prompt'].split('\n') if l.startswith('Scene ')]
        said = K.spoken_lines(auto)
        self.assertEqual(len(scenes), 1 + len(said))                              # the emotion, then one scene per spoken line
        secs = [int(l.split(' - ')[1].split(' ')[0]) for l in scenes]
        self.assertEqual(secs[1:], [K.duration_for(K.words(t)) for t in said])     # each scene as long as its own words need
        self.assertEqual(sum(secs), auto['duration'])                              # Scene timings sum to the clip
        custom = self.talk(model='kling_o3_image_reference', shots='custom')
        creq = K.request(custom, 'kling_o3_image_reference', 'custom')
        shots = creq['params']['multi_prompt']
        self.assertEqual(sum(s['duration'] for s in shots), custom['duration'])
        self.assertEqual(len(shots), 4)                                            # emotion → context → message → resolution
        self.assertTrue(all(s['prompt'].count('"') <= 2 for s in shots))          # at most one spoken line per shot
        self.assertEqual((creq['params']['multi_shots'], creq['params']['sound']), (True, 'on'))
        with self.assertRaises(ValueError):
            self.talk(model='kling3_0', shots='custom', duration=11)               # Custom runs on Kling 3.0 Omni
        with self.assertRaisesRegex(ValueError, 'not captured'):
            E.video_spec(custom, self.qc(custom), self.img)                         # Custom: preview only until the Omni contract is captured
        self.assertTrue(K.self_check(custom, 'kling_o3_image_reference', 'custom', creq['prompt'],
                                     [dict(shots[0]), dict(shots[1], duration=shots[1]['duration'] - 1), *shots[2:-1], dict(shots[-1], duration=shots[-1]['duration'] + 1)]))
        from factory.tests.test_brief47_l6 import VFACTS
        facts = dict(VFACTS, emotion_at_start='crying', ending='decision', speaker='hero_to_lens', single_shot=False)
        media = dict(duration=float(auto['duration']), width=720, height=1280, audio=False)
        self.assertNotIn('the clip cuts', E.video_blocking(auto, facts, [], dict(words=[]), media))   # planned cuts allowed
        self.assertIn('the room changes', E.video_blocking(auto, dict(facts, same_room=False), [], dict(words=[]), media))
        self.assertIn('the hero changes', E.video_blocking(auto, dict(facts, same_hero=False), [], dict(words=[]), media))
        old = E.lock('scammers', 'crying', 'first_person', 'speech', 'decision', model='kling3_0', duration=10, context=[self.lines[0]['id']],
                     message=self.lines[1]['id'], resolution='Take the free check', shots=None)
        self.assertNotIn('shots', old)
        E.verify_card(old)                                                         # a card locked before wave 49 still verifies
        self.assertEqual(E.video_spec(old, self.qc(old), self.img)['prompt_spec']['script'], 'emotion_v1')   # and keeps its old prompt
        oldspec = E.video_spec(old, self.qc(old), self.img)
        self.assertEqual((list(oldspec['media']), oldspec['params']), (['image_references'], {}))   # and its old media and params
        legacy_qc = dict(facts={k: v for k, v in facts.items() if k != 'same_room'})
        legacy = {k: v for k, v in VFACTS.items() if k != 'same_room'}
        self.assertNotIn('same_room', legacy)

    def test_tone_and_punctuation_steer_the_emotion(self):
        'L6.17'
        card = self.talk()
        req = K.request(card, 'kling3_0', 'single')
        message = card['lines']['message']
        self.assertIn(f'[Hero: {K.TONE["crying"]}]: "{message}"', req['prompt'])  # tone tag + the bank line with its own punctuation
        self.assertTrue(any(ch in message for ch in '.!?,'))

    def test_final_check_refuses_custom_params_and_a_stripped_or_edited_kling_card(self):
        'L6.16 L6.18'
        from lesson_models import plan, validate
        refs = []
        for i in range(2):
            p = self.root / f'side{i}.png'
            write_png(p, 512, 512)
            refs.append(p)
        omni = self.talk(model='kling_o3_image_reference')
        with self.assertRaises(Exception):
            plan(E.video_spec(omni, self.qc(omni), self.img, elements=refs), self.out, self.state)   # element photos need a registered own origin
        single = self.talk()
        manifest = read_json(Path(plan(E.video_spec(single, self.qc(single), self.img), self.out, self.state)['path']))
        validate(manifest)
        custom = self.talk(model='kling_o3_image_reference', shots='custom')
        smuggled = json.loads(json.dumps(manifest))
        smuggled['items'][0]['params'].update(multi_shots=True, multi_prompt=K.custom(custom))
        with self.assertRaises(ValueError):
            validate(smuggled)                                                     # Custom fields cannot ride on a single-scene plan
        stripped = json.loads(json.dumps(manifest))
        for key in ('emotion_card', 'emotion_qc', 'recipe'):
            stripped['items'][0].pop(key, None)
        stripped['items'][0]['prompt_spec']['kling_card']['face'] = 'a neutral face'
        with self.assertRaises(ValueError):
            validate(stripped)                                                     # kling_v3 without its card and QC is refused
        from video_prompts import build
        with self.assertRaises(ValueError):
            build(manifest['items'][0]['model'], stripped['items'][0]['prompt_spec'], manifest['items'][0]['media'])   # edited nested card
        for key, value in (('duration', 15), ('aspect_ratio', '16:9')):
            changed = json.loads(json.dumps(manifest))
            changed['items'][0]['params'][key] = value
            with self.assertRaises(ValueError):
                validate(changed)                                                  # length and format follow the card
        swapped = json.loads(json.dumps(manifest))
        other = self.root / 'other.png'
        write_png(other, 720, 1280)
        swapped['items'][0]['media']['start_image'] = [str(other)]
        with self.assertRaises(ValueError):
            validate(swapped)                                                      # the first frame is the QC-inspected one, in order
        auto = self.talk(shots='auto')
        from factory.tests.test_brief47_l6 import VFACTS
        from lesson_models import digest
        q = dict(facts={k: v for k, v in dict(VFACTS, emotion_at_start='crying', ending='decision', speaker='hero_to_lens').items() if k != 'same_room'},
                 card_sha256=digest(auto), video_sha256='x')
        q['qc_sha256'] = digest(q)
        with self.assertRaises(ValueError):
            E.validate_video_qc(auto, q, 'x')                                      # a wave-49 card needs same_room in its QC

    def test_photo_elements_ride_on_omni_and_video_elements_are_refused_with_the_reason(self):
        'L6.18'
        refs = []
        for i in range(2):
            p = self.root / f'angle{i}.png'
            write_png(p, 512, 512)
            refs.append(p)
        custom = self.talk(model='kling_o3_image_reference', shots='single')
        spec = E.video_spec(custom, self.qc(custom), self.img, elements=refs)
        self.assertEqual(len(spec['media']['image_references']), 3)                 # first frame + two angles of the same hero
        single = self.talk()
        with self.assertRaises(ValueError):
            E.video_spec(single, self.qc(single), self.img, elements=refs)         # kling3_0 has no reference role
        with self.assertRaises(ValueError):
            K.check_elements([self.root / f'x{i}.png' for i in range(5)])
        with patch.object(E, 'probe_media', lambda v: dict(duration=5.0)):
            with self.assertRaisesRegex(ValueError, 'no reference video'):
                K.check_elements([], video=self.img)
        with patch.object(E, 'probe_media', lambda v: dict(duration=12.0)):
            with self.assertRaisesRegex(ValueError, '3–8 s'):
                K.check_elements([], video=self.img)

    def test_prompt_follows_the_guide_and_its_self_check(self):
        'L6.19'
        card = self.talk()
        req = K.request(card, 'kling3_0', 'single')
        for part in ('Use attached image as first-frame anchor. Preserve face, clothing, room.', 'Single continuous take. No cuts. No face drift.',
                     K.NEGATIVE_BASE, K.NEG_DIALOGUE, 'Room ambient tone.'):
            self.assertIn(part, req['prompt'])
        self.assertEqual(req['problems'], [])
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'] + ' Slow push-in, then orbit left.'))
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'].replace(K.NEGATIVE_BASE, '')))
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'] + 'x' * 2600))
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'].replace('[Hero: ', '[')))        # unlabelled line
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'].replace('No music, clean dialogue priority.', '')))
        self.assertTrue(K.self_check(card, 'kling3_0', 'single', req['prompt'].replace('Handheld selfie', 'Slow push-in. Handheld selfie')))
        self.assertTrue(req['prompt'].endswith('Single continuous take. No cuts. No face drift.'))                 # closing constraints last
        auto = self.talk(shots='auto')
        areq = K.request(auto, 'kling3_0', 'auto')
        self.assertTrue(K.self_check(auto, 'kling3_0', 'auto', areq['prompt'].replace('Close-up.', 'Close-up. ' + 'x' * 520)))   # 512 per shot
        with patch.object(K, 'GUIDE_SHA256', '0' * 64):
            with self.assertRaises(ValueError):
                K.request(card, 'kling3_0', 'single')                              # a changed guide is not the lesson's guide
        observer = self.talk(perspective='third_person')
        self.assertIn('[Observer:', K.request(observer, 'kling3_0', 'single')['prompt'])


if __name__ == '__main__':
    unittest.main()
