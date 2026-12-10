import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import reference_video as RV
from factory import reference_video_prompt as P
from factory.lesson_models import visible_strings

HERE = Path(__file__).resolve().parents[1]
PRESETS = {'rules': ['Keep every line sharp and readable on a phone. No other words anywhere.'],
           'extra_brands': ['Acme', 'Cloaked', 'PersProtect'], 'min_subject_age': 45, 'subject_age': '50-65',
           'style_negatives': 'no watermark, no logo'}
BRANDS = ['Acme', 'Cloaked', 'PersProtect']

HOSTILE = {
    'what_it_is': {'format': 'talking_head', 'looks_like': 'Acme ad with words STOP THE LEAK',
                   'native_feel': 'organic_post'},
    'cast': [{'who': 'Cloaked user', 'age_range': '20-30', 'wardrobe': 'PersProtect shirt', 'role': 'presenter'}],
    'audio': {'voice': 'on_camera', 'voice_feel': 'says "buy now"', 'music': 'sign reads tense', 'sfx': []},
    'captions': {'present': True, 'weight': 'bold', 'case': 'upper', 'color': '#ffffff', 'position': 'lower third'},
    'shots': [{'n': 1, 'purpose': 'hook', 'camera_move': 'handheld', 'setting': 'text: a room',
               'light': 'PersProtect glow', 'action': 'print the words BUY NOW and smile',
               'on_screen': 'caption: BIG WORDS'},
              {'n': 2, 'purpose': 'cta', 'camera_move': 'zoom_in', 'action': 'she points down',
               'effect': 'overlay card'}],
    'look': {'device_look': 'phone_candid', 'grade': 'Cloaked grade', 'texture': ''},
    'strategy': {'awareness': 'problem_aware'},
}


def shots_of(count, length, start=0.0):
    return [{'n': i, 'start': start + (i - 1) * length, 'end': start + i * length, 'forced': False}
            for i in range(1, count + 1)]


def card_of(shots, raw=None):
    raw = dict(raw or HOSTILE)
    raw['shots'] = [dict(HOSTILE['shots'][min(pos, len(HOSTILE['shots']) - 1)], n=shot['n'])
                    for pos, shot in enumerate(shots)]
    return RV.validate_video_card(raw, shots)[0]


def record_of(shots, raw=None):
    card = card_of(shots, raw)
    frames = [{'n': s['n'], 't': (s['start'] + s['end']) / 2, 'path': 'x.jpg', 'ocr': ['STOP THE LEAK']}
              for s in shots]
    speech_by_shot = ['Order now from Acme.', 'It works.'][:len(shots)]
    while len(speech_by_shot) < len(shots):
        speech_by_shot.append('')
    return {'schema': 'persprotect.reference-card/v1', 'id': 'a' * 16, 'media': 'video',
            'measured': {'duration': shots[-1]['end'], 'width': 1080, 'height': 1920, 'ratio': '9:16',
                         'shots': shots, 'first_frame_palette': [{'hex': '#ff0000', 'share': 0.5}]},
            'frames': frames, 'speech': {'status': 'given', 'text': 'Order now from Acme. It works.'},
            'speech_by_shot': speech_by_shot, 'card': card}


def make_record(raw_shots, shots, ocr=None, speech=''):
    raw = {'what_it_is': {'format': 'talking_head', 'looks_like': 'selfie video', 'native_feel': 'organic_post'},
           'cast': [{'who': 'a woman', 'age_range': '50-60', 'wardrobe': 'grey jacket', 'role': 'presenter'}],
           'audio': {'voice': 'on_camera', 'voice_feel': 'calm', 'music': 'none'},
           'captions': {'present': True, 'weight': 'bold', 'case': 'upper', 'color': '#ffffff'},
           'shots': raw_shots}
    card = RV.validate_video_card(raw, shots)[0]
    frames = [{'n': s['n'], 't': (s['start'] + s['end']) / 2, 'path': 'x.jpg', 'ocr': ocr or []} for s in shots]
    speech_by_shot = ([speech] + [''] * (len(shots) - 1)) if speech else [''] * len(shots)
    return {'schema': 'persprotect.reference-card/v1', 'id': 'a' * 16, 'media': 'video',
            'measured': {'duration': shots[-1]['end'], 'width': 1080, 'height': 1920, 'ratio': '9:16',
                         'shots': shots, 'first_frame_palette': [{'hex': '#ff0000', 'share': 0.5}]},
            'frames': frames, 'speech': {'status': 'given', 'text': speech}, 'speech_by_shot': speech_by_shot,
            'card': card}


def real_shape():
    shots = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False},
             {'n': 2, 'start': 6.0, 'end': 6.9, 'forced': False},
             {'n': 3, 'start': 6.9, 'end': 12.9, 'forced': False},
             {'n': 4, 'start': 12.9, 'end': 13.8, 'forced': False},
             {'n': 5, 'start': 13.8, 'end': 14.8, 'forced': False}]
    raw_shots = [{'n': 1, 'purpose': 'hook', 'shot_size': 'close', 'camera_move': 'handheld',
                  'subject': 'a man', 'action': 'he talks to the camera'},
                 {'n': 2, 'purpose': 'demo', 'shot_size': 'screen', 'subject': 'a phone screen',
                  'on_screen': 'an app dashboard'},
                 {'n': 3, 'purpose': 'proof', 'shot_size': 'close', 'subject': 'a man',
                  'action': 'he holds the phone up'},
                 {'n': 4, 'purpose': 'demo', 'shot_size': 'screen', 'subject': 'a monitor',
                  'on_screen': 'a report'},
                 {'n': 5, 'purpose': 'transition', 'subject': 'black frame', 'action': 'fade to black'}]
    return shots, raw_shots


class PlanClipsTests(unittest.TestCase):
    def test_real_shape_routes_by_kind(self):
        shots, raw_shots = real_shape()
        card = RV.validate_video_card({'what_it_is': {'format': 'mixed'}, 'shots': raw_shots}, shots)[0]
        plan = P.plan_clips(card, {'shots': shots}, model='kling3_0')
        self.assertEqual([c['route'] for c in plan['clips']],
                         ['generate', 'still_insert', 'generate', 'still_insert', 'skip'])
        self.assertEqual(plan['clips'][1]['duration'], 0.9)
        self.assertEqual(plan['clips'][1]['target_seconds'], 0.9)
        self.assertEqual(plan['clips'][0]['duration'], 6)
        self.assertFalse(plan['clips'][0]['stretched'])
        self.assertEqual(plan['dropped_clips'], [])

    def test_short_live_shot_is_stretched_to_the_minimum(self):
        shots = [{'n': 1, 'start': 0.0, 'end': 1.8, 'forced': False}]
        raw_shots = [{'n': 1, 'purpose': 'hook', 'subject': 'a man', 'action': 'he talks'}]
        card = RV.validate_video_card({'what_it_is': {'format': 'talking_head'}, 'shots': raw_shots}, shots)[0]
        clip = P.plan_clips(card, {'shots': shots}, model='kling3_0')['clips'][0]
        self.assertEqual(clip['duration'], 3)
        self.assertEqual(clip['target_seconds'], 1.8)
        self.assertTrue(clip['stretched'])

    def test_short_shots_grouped_to_the_minimum(self):
        shots = shots_of(20, 0.7)
        card = card_of(shots)
        plan = P.plan_clips(card, {'shots': shots}, model='kling3_0')
        self.assertTrue(plan['clips'])
        for clip in plan['clips']:
            self.assertEqual(clip['route'], 'generate')
            self.assertGreaterEqual(clip['duration'], 3)
            self.assertLessEqual(clip['duration'], 10)
        covered = [n for clip in plan['clips'] + plan['dropped_clips'] for n in clip['shots']]
        self.assertEqual(sorted(covered), [s['n'] for s in shots])

    def test_screen_and_black_do_not_count_against_max_clips(self):
        shots, raw_shots = real_shape()
        card = RV.validate_video_card({'what_it_is': {'format': 'mixed'}, 'shots': raw_shots}, shots)[0]
        plan = P.plan_clips(card, {'shots': shots}, model='kling3_0', max_clips=1)
        self.assertEqual([c['route'] for c in plan['clips']],
                         ['generate', 'still_insert', 'still_insert', 'skip'])
        self.assertEqual([c['route'] for c in plan['dropped_clips']], ['generate'])

    def test_seedance_minimum_is_four(self):
        shots = shots_of(1, 2.0)
        card = card_of(shots)
        plan = P.plan_clips(card, {'shots': shots}, model='seedance_2_0')
        self.assertEqual(plan['clips'][0]['duration'], 4)
        self.assertTrue(plan['clips'][0]['stretched'])

    def test_over_max_clips_goes_to_dropped(self):
        shots = shots_of(20, 0.7)
        card = card_of(shots)
        plan = P.plan_clips(card, {'shots': shots}, model='kling3_0', max_clips=1)
        self.assertEqual(len(plan['clips']), 1)
        self.assertTrue(plan['dropped_clips'])

    def test_multi_shot_flag(self):
        shots = shots_of(3, 1.0)
        card = card_of(shots)
        plan = P.plan_clips(card, {'shots': shots}, model='seedance_2_0')
        self.assertEqual(plan['clips'][0]['shots'], [1, 2, 3])
        self.assertTrue(plan['clips'][0]['multi_shot'])


class FrameKindTests(unittest.TestCase):
    def compile(self, record, copy, **kwargs):
        kwargs.setdefault('presets', PRESETS)
        kwargs.setdefault('brands', BRANDS)
        return P.compile_video(record, copy, **kwargs)

    def test_presenter_frame_has_subject_and_no_lettering(self):
        shots = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False}]
        raw_shots = [{'n': 1, 'purpose': 'hook', 'shot_size': 'close', 'camera_move': 'handheld',
                      'subject': 'a woman', 'action': 'she talks to the camera', 'setting': 'a kitchen'}]
        result = self.compile(make_record(raw_shots, shots), {'lines': []})
        clip = result['clips'][0]
        self.assertEqual(clip['route'], 'generate')
        self.assertIn('SUBJECT: a new adult, not any person from an earlier image.', clip['frame_prompt'])
        self.assertIn('a woman', clip['frame_prompt'])
        self.assertIn('50-60', clip['frame_prompt'])
        self.assertIn('grey jacket', clip['frame_prompt'])
        self.assertNotIn('LETTERING', clip['frame_prompt'])
        self.assertEqual(visible_strings(clip['frame_prompt']), [])

    def test_screen_clip_lettering_and_live_overlay(self):
        shots, raw_shots = real_shape()
        record = make_record(raw_shots, shots)
        result = self.compile(record, {'lines': [
            {'role': 'screen', 'clip': 1, 'text': 'Check your info'},
            {'role': 'screen', 'clip': 2, 'text': 'Your report is ready'}]})
        live = result['clips'][0]
        screen = result['clips'][1]
        self.assertEqual(live['route'], 'generate')
        self.assertNotIn('SUBJECT: a new adult', screen['frame_prompt'])
        self.assertIn('Check your info', live['overlay_lines'])
        self.assertNotIn('Check your info', live['frame_prompt'])
        self.assertIn('LETTERING', screen['frame_prompt'])
        self.assertIn('Your report is ready', screen['frame_prompt'])
        self.assertEqual(visible_strings(screen['frame_prompt']), ['Your report is ready'])
        self.assertEqual(screen['visible_text'], ['Your report is ready'])

    def test_screen_clip_without_lines_needs_copy(self):
        shots, raw_shots = real_shape()
        record = make_record(raw_shots, shots)
        result = self.compile(record, {'lines': []})
        self.assertTrue(result['clips'][1]['needs_copy'])
        self.assertNotIn('LETTERING', result['clips'][1]['frame_prompt'])


class MotionPromptTests(unittest.TestCase):
    def live(self, speech=''):
        shots = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False}]
        raw_shots = [{'n': 1, 'purpose': 'hook', 'shot_size': 'close', 'camera_move': 'handheld',
                      'subject': 'a woman', 'action': 'She looks into the lens'}]
        return make_record(raw_shots, shots, speech=speech)

    def test_order_kling_seedance_and_gemini(self):
        record = self.live()
        kling = P.compile_video(record, {'lines': []}, presets=PRESETS, brands=BRANDS, model='kling3_0')
        lines = kling['clips'][0]['motion_prompt'].splitlines()
        self.assertTrue(lines[0].startswith('Right from the first frame:'))
        self.assertIn('seconds, 9:16, one continuous take, no cuts.', lines[1])
        self.assertTrue(lines[2].startswith('The supplied image is the exact first frame'))

        seedance = P.compile_video(record, {'lines': []}, presets=PRESETS, brands=BRANDS, model='seedance_2_0')
        self.assertTrue(seedance['clips'][0]['motion_prompt'].startswith('SHOOTING SCRIPT.'))
        gemini = P.compile_video(record, {'lines': []}, presets=PRESETS, brands=BRANDS, model='gemini_omni')
        self.assertTrue(gemini['clips'][0]['motion_prompt'].startswith('<FIRST_FRAME>'))

    def test_visible_strings_is_speech_lines_only(self):
        record = self.live()
        result = P.compile_video(record, {'lines': [{'role': 'speech', 'clip': 1, 'text': 'The result is clear'}]},
                                 presets=PRESETS, brands=BRANDS)
        clip = result['clips'][0]
        self.assertIn('The person says exactly: "The result is clear"', clip['motion_prompt'])
        self.assertEqual(visible_strings(clip['motion_prompt']), ['The result is clear'])
        self.assertEqual(clip['spoken_text'], ['The result is clear'])
        self.assertNotIn('Material response', clip['motion_prompt'])

    def test_first_letter_lowercased(self):
        record = self.live()
        result = P.compile_video(record, {'lines': []}, presets=PRESETS, brands=BRANDS)
        self.assertIn('Right from the first frame: she looks into the lens.', result['clips'][0]['motion_prompt'])

    def test_speech_line_lengthens_duration(self):
        record = self.live()
        text = ' '.join(['word'] * 24)
        result = P.compile_video(record, {'lines': [{'role': 'speech', 'clip': 1, 'text': text}]},
                                 presets=PRESETS, brands=BRANDS)
        clip = result['clips'][0]
        self.assertEqual(clip['duration'], 10)
        self.assertIn('10 seconds', clip['motion_prompt'])

    def test_too_long_speech_goes_to_problems(self):
        record = self.live()
        text = ' '.join(['word'] * 40)
        result = P.compile_video(record, {'lines': [{'role': 'speech', 'clip': 1, 'text': text}]},
                                 presets=PRESETS, brands=BRANDS)
        clip = result['clips'][0]
        self.assertIn('speech too long for one clip; split it', clip['problems'])
        self.assertIn('6 seconds', clip['motion_prompt'])


class CompileTests(unittest.TestCase):
    def compile(self, record, copy, **kwargs):
        kwargs.setdefault('presets', PRESETS)
        kwargs.setdefault('brands', BRANDS)
        return P.compile_video(record, copy, **kwargs)

    def test_hostile_invariant(self):
        record = record_of(shots_of(2, 6.0))
        result = self.compile(record, {'lines': [{'role': 'screen', 'clip': 1, 'text': 'Check your info'},
                                                 {'role': 'speech', 'clip': 1, 'text': 'The result is clear'}]})
        self.assertEqual(len(result['clips']), 2)
        for clip in result['clips']:
            self.assertEqual(visible_strings(clip['frame_prompt']), clip['visible_text'])
        self.assertEqual(result['clips'][0]['overlay_lines'], ['Check your info'])
        self.assertEqual(result['clips'][0]['visible_text'], [])
        self.assertEqual(result['clips'][1]['visible_text'], [])

        for clip in result['clips']:
            blob = clip['frame_prompt'] + '\n' + clip['motion_prompt']
            for word in ('Acme', 'Cloaked', 'PersProtect', 'STOP THE LEAK', 'BUY NOW', 'BIG WORDS',
                         'Order now from Acme'):
                self.assertNotIn(word, blob)
        self.assertNotIn('The result is clear', result['clips'][0]['frame_prompt'])

    def test_frame_ratio_and_palette(self):
        record = record_of(shots_of(2, 6.0))
        result = self.compile(record, {'lines': []})
        self.assertEqual(result['ratio'], '9:16')
        self.assertIn('Tall vertical 9:16', result['clips'][0]['frame_prompt'])
        self.assertIn('#ff0000', result['clips'][0]['frame_prompt'])

    def test_word_budget_and_unfilled(self):
        record = record_of(shots_of(2, 6.0))
        record['card']['shots'][0]['purpose'] = 'hook'
        result = self.compile(record, {'lines': [{'role': 'screen', 'clip': 1, 'text': 'Check'}]})
        budgets = {row['clip']: row['words'] for row in result['word_budget']}
        self.assertEqual(budgets[1], 4)  # "Order now from Acme."
        self.assertEqual(budgets[2], 2)  # "It works."
        self.assertEqual(result['unfilled'], [2])  # clip 2 has speech words but no line

    def test_bad_line_raises(self):
        record = record_of(shots_of(2, 6.0))
        from factory.reference_card import CardError
        with self.assertRaises(CardError):
            self.compile(record, {'lines': [{'role': 'voice', 'clip': 1, 'text': 'x'}]})
        with self.assertRaises(CardError):
            self.compile(record, {'lines': [{'role': 'speech', 'clip': 1, 'text': 'say "hi"'}]})

    def test_rules_are_not_scrubbed(self):
        record = record_of(shots_of(1, 6.0))
        presets = dict(PRESETS, rules=['No device logo.'])
        result = self.compile(record, {'lines': []}, presets=presets)
        self.assertIn('No device logo.', result['clips'][0]['frame_prompt'])

    def test_short_caption_phrase_still_scrubbed(self):
        record = record_of(shots_of(1, 6.0))
        record['frames'][0]['ocr'] = ['in the', 'text message', 'your data now']
        record['speech'] = {'status': 'given', 'text': 'ok. live in the now is real.'}
        self.assertEqual(P._observed(record), ['your data now', 'live in the now is real.'])

    def test_format_rules_in_live_frame_prompt(self):
        shots = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False}]
        raw_shots = [{'n': 1, 'purpose': 'hook', 'subject': 'a woman', 'action': 'she talks'}]
        record = make_record(raw_shots, shots)
        rules = {'token': 'post-it', 'protect': 'keep it short', 'anatomy': ['The base image holds every word']}
        result = self.compile(record, {'lines': []}, format_rules=rules)
        prompt = result['clips'][0]['frame_prompt']
        self.assertIn('FORMAT: post it.', prompt)
        self.assertIn('It must hold: keep it short', prompt)
        self.assertIn('- The base image holds every word', prompt)
        self.assertEqual(visible_strings(prompt), [])

    def test_captions_block(self):
        record = record_of(shots_of(1, 6.0))
        result = self.compile(record, {'lines': []})
        captions = result['captions']
        self.assertTrue(captions['present'])
        self.assertIn(captions['style'], ('bold, upper letters, color #ffffff, lower third',))
        self.assertEqual(captions['note_ru'], 'Подписи добавляются при монтаже, не генератором.')


class TemplateTests(unittest.TestCase):
    def test_template_placeholders(self):
        shots, raw_shots = real_shape()
        record = make_record(raw_shots, shots)
        result = P.template_video(record, presets=PRESETS, brands=BRANDS)
        blob = ''
        for clip in result['clips']:
            blob += clip['frame_prompt'] + '\n' + clip['motion_prompt']
            for line in clip.get('overlay_lines') or []:
                blob += '\n' + line
        live = result['clips'][0]
        screen = result['clips'][1]
        self.assertEqual(live['overlay_lines'], ['[caption line, up to 6 words]'])
        self.assertIn('The person says exactly: [speech line, up to', live['motion_prompt'])
        self.assertIn('[screen words]', screen['frame_prompt'])
        for word in ('Acme', 'Cloaked', 'PersProtect', 'STOP THE LEAK', 'BUY NOW', 'Order now from Acme'):
            self.assertNotIn(word, blob)
        self.assertNotIn('"', blob)


class ProductVideoTests(unittest.TestCase):
    def test_product_subject_prints_the_hero(self):
        shots = [{'n': 1, 'start': 0.0, 'end': 6.0, 'forced': False}]
        raw = {'what_it_is': {'format': 'voiceover_broll', 'looks_like': 'a clean studio ad'},
               'product': {'present': True, 'what': 'shampoo bottles', 'physical': True,
                           'idea_without_product': 'two handwritten sticky notes'},
               'shots': [{'n': 1, 'purpose': 'hook', 'subject': 'two shampoo bottles',
                          'action': 'they sit on a table', 'setting': 'a studio with shampoo bottles'}]}
        card = RV.validate_video_card(raw, shots)[0]
        record = {'schema': 'persprotect.reference-card/v1', 'id': 'a' * 16, 'media': 'video',
                  'measured': {'duration': 6.0, 'width': 1080, 'height': 1920, 'ratio': '9:16',
                               'shots': shots, 'first_frame_palette': [{'hex': '#ff0000', 'share': 0.5}]},
                  'frames': [{'n': 1, 't': 3.0, 'path': 'x.jpg', 'ocr': []}],
                  'speech': {'status': 'given', 'text': ''}, 'speech_by_shot': [''], 'card': card}
        result = P.compile_video(record, {'lines': []}, presets=PRESETS, brands=BRANDS,
                                 hero='an ordinary smartphone with its screen lit')
        prompt = result['clips'][0]['frame_prompt']
        self.assertIn('SUBJECT: an ordinary smartphone with its screen lit.', prompt)
        self.assertNotIn('shampoo', prompt.lower())
        self.assertEqual(visible_strings(prompt), [])


class RecipeHintTests(unittest.TestCase):
    def hint(self, fmt, shots=None, voice=None):
        shots = shots or [{'n': 1, 'purpose': 'hook'}]
        measured = [{'n': shot['n'], 'start': float(i), 'end': float(i) + 2.0, 'forced': False}
                    for i, shot in enumerate(shots)]
        raw = {'what_it_is': {'format': fmt}, 'shots': shots}
        if voice is not None:
            raw['audio'] = {'voice': voice}
        card = RV.validate_video_card(raw, measured)[0]
        return P.recipe_hint(card)

    def test_table(self):
        expected = {'talking_head': 'ugc_talking_presenter', 'ugc_story': 'ugc-story',
                    'voiceover_broll': 'faceless_voiced_montage', 'screen_demo': 'faceless_voiced_ui_montage',
                    'text_story': 'living_static_text_story', 'skit_dialogue': 'staged_dialogue_two_roles',
                    'slideshow': 'faceless_voiced_montage', 'animation': 'motion_graphic_ui_card',
                    'podcast_clip': 'none', 'news_style': 'none', 'mixed': 'living_static_text_story'}
        for fmt, recipe in expected.items():
            with self.subTest(fmt=fmt):
                result = self.hint(fmt)
                self.assertEqual(result['recipe'], recipe)
                self.assertTrue(result['why'])

    def test_talking_head_sandwich(self):
        shots = [{'n': 1, 'purpose': 'hook', 'subject': 'a man', 'action': 'he talks'},
                 {'n': 2, 'purpose': 'demo', 'shot_size': 'screen', 'subject': 'a phone screen'}]
        result = self.hint('talking_head', shots=shots, voice='on_camera')
        self.assertEqual(result['recipe'], 'ugc_talking_head_ui_sandwich')

    def test_mixed_montage_cases(self):
        shots = [{'n': 1, 'purpose': 'demo', 'shot_size': 'screen', 'subject': 'a phone screen'}]
        self.assertEqual(self.hint('mixed', shots=shots, voice='voice_over')['recipe'],
                         'faceless_voiced_ui_montage')
        live = [{'n': 1, 'purpose': 'hook', 'subject': 'a man', 'action': 'he talks'}]
        self.assertEqual(self.hint('mixed', shots=live, voice='voice_over')['recipe'],
                         'faceless_voiced_montage')
        self.assertEqual(self.hint('mixed', shots=live, voice='none')['recipe'],
                         'living_static_text_story')


if __name__ == '__main__':
    unittest.main()
