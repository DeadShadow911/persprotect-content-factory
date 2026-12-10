# -*- coding: utf-8 -*-
"""Простые предупреждения смысла человеческим языком: jargon, chain_jump, first_screen_partial,
email_unnamed, story_wordy, they_unanchored, brand_unnamed, scene_mood, harm_missing (warn) и
§25/§26/§27 в задании модели (dossier.prompt_block на второй версии досье).

Проверяет: три новых правила check_banner и что ни одно из них не блокирует; на досье с §25, §26 и §27
задание модели получает «Product for copywriters», «Situations and honest bridges» и «Whole stories in 12 words (§27)»,
без них — ничего нового.

Запуск: python -m unittest tests.test_meaning_plain -v
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FACTORY))

import meaning  # noqa: E402
import dossier  # noqa: E402

PLAIN_RULES = ('jargon', 'chain_jump', 'first_screen_partial', 'email_unnamed',
               'story_wordy', 'they_unanchored', 'brand_unnamed', 'scene_mood', 'harm_missing',
               'bridge_missing', 'result_missing', 'no_person', 'it_unanchored')

# Те же строки, что tests/test_dossier_gate.py строит для второй версии: минимальная таблица §19.
S19 = """## 19. Promise table

| ID | How we may say it | Status | Countries | Never write (pattern) | How it really is | Source | Decided |
|---|---|---|---|---|---|---|---|
| PR01 | Free check of your email. | ok | all | — | email only | notion | Max |
| PR02 | Removal requests, as your agent. | hedge | US only | — | requests, not a result | terms | Max |
| PR03 | We keep checking. | unknown | — | `\\b(?:every\\|each)\\s+30\\s+days\\b\\|\\bcheck\\w*\\s+monthly\\b` | code says 3 months | code | Max |
| PR05 | Fewer ways to reach you. | no | — | `\\bcalls?\\s+(?:will\\s+)?stop\\b` | complaint No. 1 | notion | Max |
| PR06 | The app as on the site. | owner-ok | — | `\\bour\\s+app\\b` | not in the store | store | Max |
| PR11 | No removal outside the US. | no | AU, CA, GB | — | removal is US-only | code | Max |
"""

S25_S26 = """
## 25. Product for copywriters

### 25.1 What the person gets

The person gets removal requests sent for them.

## 26. Situations and honest bridges

| ID | Direction | Situation | Honest bridge |
|---|---|---|---|
| S1 | SC | Spam calls again | The bridge is about the email check |

## 27. Whole stories in 12 words

### 27.1 The shape

Moment, PersProtect's step, result.

## 28. What to take next outside the US

| ID | Situation | Sum |
|---|---|---|
| S2 | A scam text uses your full name | **9** |

1. Take the top rows first.
"""

_CACHES = (dossier._text, dossier._angles, dossier._formats, dossier._metaphors, dossier._personas,
           dossier._themes, dossier._promises, dossier._passports, dossier._bundles)


def clear_dossier_caches():
    for cache in _CACHES:
        cache.cache_clear()


def card(d, lines, first_screen=''):
    """Минимальная карточка в форме check_banner: одна запись направления."""
    entry = {'d': d, 'hook_type': 'question-provocation', 'motivation': 'curiosity',
             'first_screen': first_screen, 'lines': lines}
    return {'id': 'x', 'mode': 'A', 'ref_market': 'other', 'directions': [entry]}


def plain(rules):
    return [f for f in rules if f['rule'] in PLAIN_RULES]


class TestPlainWarnings(unittest.TestCase):
    def test_jargon_finds_list(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'The list stays.', 'cta': 'See why'})))
        self.assertEqual([f['rule'] for f in got], ['jargon', 'brand_unnamed', 'harm_missing', 'no_person'])
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.lines')
        self.assertIn('list', got[0]['text'])

    def test_mailing_lists_pass(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'Leave mailing lists in one tap', 'cta': 'See how'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'harm_missing', 'no_person'])

    def test_chain_jump_calls_to_email(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'Spam calls again?',
                                                     'sub': 'Blocking hides one caller.',
                                                     'cta': 'Free email check'})))
        self.assertEqual([f['rule'] for f in got], ['chain_jump', 'brand_unnamed', 'no_person'])
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.lines')

    def test_chain_jump_with_leak_in_head_passes(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'Spam calls again?',
                                                     'sub': 'Your number may be in a leak.',
                                                     'cta': 'Free email check'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'no_person'])

    def test_first_screen_partial(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'x', 'cta': 'See why'},
                                                first_screen='Ever get suspicious calls? (partial match)')))
        self.assertEqual([f['rule'] for f in got], ['first_screen_partial', 'brand_unnamed', 'harm_missing', 'no_person'])
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.first_screen')

    def test_first_screen_full(self):
        got = plain(meaning.check_banner(card('SP', {'head': 'x', 'cta': 'See why'},
                                                first_screen="The calls just won't stop")))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'harm_missing', 'no_person'])

    # email_unnamed: six examples from the spec
    def test_email_unnamed_cta_leak_no_email(self):
        """Example 1: button about leaks, no word email anywhere -> warn."""
        got = plain(meaning.check_banner(card('SP', {'head': 'Spam calls again?',
                                                     'sub': 'Your number could be in a leak.',
                                                     'cta': 'See what leaked'})))
        self.assertEqual([f['rule'] for f in got], ['email_unnamed', 'brand_unnamed', 'no_person'])
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.lines')

    def test_email_unnamed_cta_leak_with_email(self):
        """Example 2: button contains 'email' -> no warning."""
        got = plain(meaning.check_banner(card('SP', {'head': 'Spam calls again?',
                                                     'sub': 'Your number could be in a leak.',
                                                     'cta': 'See what leaked with your email'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'no_person'])

    def test_email_unnamed_email_in_body(self):
        """Example 3: 'email' appears in sub -> no warning."""
        got = plain(meaning.check_banner(card('SP', {'head': 'My number was in a leak',
                                                     'sub': 'Checking my email showed it',
                                                     'cta': 'Check my email'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'harm_missing', 'bridge_missing', 'it_unanchored'])

    def test_email_unnamed_another_example_fires(self):
        """Example 4: parcel text, leak in cta, no email anywhere -> warn."""
        got = plain(meaning.check_banner(card('SP', {'head': 'A parcel text that knows your name?',
                                                     'sub': 'It may come from a leak.',
                                                     'cta': 'See what leaked'})))
        self.assertEqual([f['rule'] for f in got], ['email_unnamed', 'brand_unnamed', 'harm_missing', 'it_unanchored'])
        self.assertEqual(got[0]['level'], 'warn')

    def test_email_unnamed_no_leak_word_in_cta(self):
        """Example 5: cta has no leak/breach word -> no warning."""
        got = plain(meaning.check_banner(card('SP', {'head': 'x', 'cta': 'See why'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'harm_missing', 'no_person'])

    def test_email_unnamed_email_with_hyphen(self):
        """Example 6: 'E-mail' in sub counts (case-insensitive) -> no warning."""
        got = plain(meaning.check_banner(card('SP', {'head': 'Leaks can hold names and numbers.',
                                                     'sub': 'See what leaked with your E-mail.',
                                                     'cta': 'See what leaked'})))
        self.assertEqual([f['rule'] for f in got], ['brand_unnamed', 'harm_missing', 'no_person'])

    def test_none_of_the_three_blocks(self):
        cases = [
            card('SP', {'head': 'The list stays.', 'cta': 'See why'}),
            card('SP', {'head': 'Spam calls again?', 'sub': 'Blocking hides one caller.', 'cta': 'Free email check'}),
            card('SP', {'head': 'x', 'cta': 'See why'}, first_screen='Ever get suspicious calls? (partial match)'),
            card('SP', {'head': 'Spam calls again?', 'sub': 'Your number could be in a leak.', 'cta': 'See what leaked'}),
        ]
        for c in cases:
            for f in meaning.check_banner(c):
                self.assertNotEqual((f['rule'], f['level']), ('jargon', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('chain_jump', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('first_screen_partial', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('email_unnamed', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('story_wordy', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('they_unanchored', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('brand_unnamed', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('scene_mood', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('harm_missing', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('bridge_missing', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('result_missing', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('no_person', 'block'), f)
                self.assertNotEqual((f['rule'], f['level']), ('it_unanchored', 'block'), f)

    # --- three new rules: story_wordy, they_unanchored, brand_unnamed

    def test_story_wordy_they_unanchored_brand_unnamed_example1(self):
        """Example 1: they in hook, 23 words, no PersProtect -> all three."""
        got = plain(meaning.check_banner(card('SP', {
            'hook': "I'm quite concerned they have my phone number and legal name.",
            'sub': 'Leaks can hold names and numbers. See what leaked with your email.',
            'cta': 'See what leaked'
        })))
        rules = [f['rule'] for f in got]
        self.assertIn('story_wordy', rules)
        self.assertIn('they_unanchored', rules)
        self.assertIn('brand_unnamed', rules)
        self.assertNotIn('email_unnamed', rules)
        for f in got:
            self.assertEqual(f['level'], 'warn')

    def test_story_wordy_they_unanchored_brand_unnamed_example2(self):
        """Example 2: PersProtect in hook, no they -> none of the three."""
        got = plain(meaning.check_banner(card('SP', {
            'hook': '"My bank" emailed. PersProtect flagged it fake.',
            'sub': "I didn't click.",
            'cta': 'See what leaked'
        })))
        rules = [f['rule'] for f in got]
        self.assertNotIn('story_wordy', rules)
        self.assertNotIn('they_unanchored', rules)
        self.assertNotIn('brand_unnamed', rules)

    def test_they_unanchored_not_on_first_line(self):
        """Example 3: 'They' is in sub (second line), not first line -> no they_unanchored, no brand_unnamed."""
        got = plain(meaning.check_banner(card('SP', {
            'hook': 'A scam text used my full name.',
            'sub': 'They knew it from a leak. PersProtect shows which.',
            'cta': 'Check my email'
        })))
        rules = [f['rule'] for f in got]
        self.assertNotIn('they_unanchored', rules)
        self.assertNotIn('brand_unnamed', rules)

    def test_they_unanchored_fires_on_their(self):
        """Example 4: first line starts with 'Their' -> they_unanchored, brand_unnamed."""
        got = plain(meaning.check_banner(card('SP', {
            'hook': 'Their texts never stop.',
            'cta': 'See why'
        })))
        rules = [f['rule'] for f in got]
        self.assertIn('they_unanchored', rules)
        self.assertIn('brand_unnamed', rules)

    def test_story_wordy_22_words(self):
        """Example 5: 22 words -> story_wordy, brand_unnamed."""
        got = plain(meaning.check_banner(card('SP', {
            'hook': 'Nobody tells you daily spam calls can start with one old leak.',
            'sub': 'Your number may sit in a leak with your email.',
            'cta': 'See what leaked'
        })))
        rules = [f['rule'] for f in got]
        self.assertIn('story_wordy', rules)
        self.assertIn('brand_unnamed', rules)

    def test_story_wordy_boundary_18_passes(self):
        """Boundary: exactly 18 words in big text -> no story_wordy."""
        big = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        self.assertEqual(len(big.split()), 17)
        # need exactly 18; add one more word
        big18 = big + ' eighteen'
        self.assertEqual(len(big18.split()), 18)
        got = plain(meaning.check_banner(card('SP', {
            'hook': big18,
            'cta': 'Go'
        })))
        rules = [f['rule'] for f in got]
        self.assertNotIn('story_wordy', rules)

    def test_story_wordy_boundary_19_fires(self):
        """Boundary: exactly 19 words in big text -> story_wordy."""
        big = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'
        self.assertEqual(len(big.split()), 19)
        got = plain(meaning.check_banner(card('SP', {
            'hook': big,
            'cta': 'Go'
        })))
        rules = [f['rule'] for f in got]
        self.assertIn('story_wordy', rules)


class TestSceneMood(unittest.TestCase):
    """scene_mood: на картинке улыбка или спокойствие, а строки про беду."""

    def test_smiling_man_with_complaint(self):
        c = card('SP', {'hook': 'I blocked number after number', 'cta': 'Check my email'})
        c['directions'][0]['scene'] = 'Улыбающийся мужчина с телефоном дома'
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.scene')

    def test_cheerful_man_with_spam(self):
        c = card('SP', {'hook': 'Spam calls again?', 'cta': 'See why'})
        c['directions'][0]['scene'] = 'Selfie of a cheerful man in his sixties'
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 1)

    def test_tired_serious_no_smile(self):
        c = card('SP', {'hook': 'Spam calls again?', 'cta': 'See why'})
        c['directions'][0]['scene'] = 'Усталый серьёзный мужчина без улыбки'
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 0)

    def test_not_smiling(self):
        c = card('SP', {'hook': 'Spam calls again?', 'cta': 'See why'})
        c['directions'][0]['scene'] = 'A man, not smiling, holds his phone'
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 0)

    def test_calm_sea_no_pain(self):
        c = card('SP', {'hook': 'Cancel anytime.', 'cta': 'Start'})
        c['directions'][0]['scene'] = 'A calm sea at dawn'
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 0)

    def test_no_scene(self):
        c = card('SP', {'hook': 'Spam calls again?', 'cta': 'See why'})
        got = [f for f in meaning.check_banner(c) if f['rule'] == 'scene_mood']
        self.assertEqual(len(got), 0)

    def test_scene_mood_never_blocks(self):
        c = card('SP', {'hook': 'I blocked number after number', 'cta': 'Check my email'})
        c['directions'][0]['scene'] = 'Улыбающийся мужчина с телефоном дома'
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('scene_mood', 'block'))


class TestHarmMissing(unittest.TestCase):
    """harm_missing: крупный текст ни словом о том, что пошло не так (деньги, аккаунт, мошенник, испуг)."""

    def _rules(self, lines):
        return [f['rule'] for f in plain(meaning.check_banner(card('SP', lines)))]

    def test_harm_missing_present_password_reset(self):
        rules = self._rules({'hook': 'I never asked for that password reset.',
                             'sub': 'PersProtect warned me. I changed it in time.',
                             'cta': 'See what leaked'})
        self.assertIn('harm_missing', rules)

    def test_harm_missing_present_email_in_new_leak(self):
        rules = self._rules({'hook': 'My email was in a new leak.',
                             'sub': 'PersProtect told me. I changed one password.',
                             'cta': 'Check my email'})
        self.assertIn('harm_missing', rules)

    def test_harm_missing_present_breach_letter(self):
        rules = self._rules({'hook': 'One breach letter is rarely the only leak.',
                             'sub': 'See which leaks your email is in.',
                             'cta': 'See what leaked'})
        self.assertIn('harm_missing', rules)

    def test_harm_missing_absent_spam_caller(self):
        rules = self._rules({'hook': 'I blocked every spam caller. New ones kept calling.',
                             'sub': 'PersProtect showed which leaks had my email.',
                             'cta': 'See what leaked'})
        self.assertNotIn('harm_missing', rules)

    def test_harm_missing_absent_scam_text(self):
        rules = self._rules({'hook': 'A scam text used my full name.',
                             'sub': 'PersProtect showed the leaks that had it.',
                             'cta': 'Check my email'})
        self.assertNotIn('harm_missing', rules)

    def test_harm_missing_absent_bank_account(self):
        rules = self._rules({'hook': 'Someone tried my bank account at 2 a.m.',
                             'sub': 'PersProtect warned me in time.',
                             'cta': 'Check my email'})
        self.assertNotIn('harm_missing', rules)

    def test_harm_missing_absent_fake_shop(self):
        rules = self._rules({'hook': 'Mum nearly paid £800 to a fake shop.',
                             'cta': 'Check her email'})
        self.assertNotIn('harm_missing', rules)

    def test_harm_missing_warn_and_where(self):
        got = [f for f in plain(meaning.check_banner(card('SP', {
            'hook': 'My email was in a new leak.', 'cta': 'Check my email'}))) if f['rule'] == 'harm_missing']
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]['level'], 'warn')
        self.assertEqual(got[0]['where'], 'SP.lines')

    def test_harm_missing_never_blocks(self):
        c = card('SP', {'hook': 'My email was in a new leak.', 'cta': 'Check my email'})
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('harm_missing', 'block'))


class TestBridgeMissing(unittest.TestCase):
    """bridge_missing: боль в хуке, а после неё только email, без слова про сами данные."""

    def test_bridge_missing_present_calls(self):
        """Hook has calls pain, sub has email but no number/phone word -> bridge_missing; 'I' prevents no_person."""
        got = meaning.check_banner(card('SP', {'hook': 'I blocked every spam caller. New ones kept calling.',
                                               'subtext': 'PersProtect showed which leaks had my email.',
                                               'cta': 'See what leaked'}))
        rules = [f['rule'] for f in got]
        self.assertIn('bridge_missing', rules)
        self.assertNotIn('no_person', rules)  # 'I' is a person word
        for f in got:
            if f['rule'] == 'bridge_missing':
                self.assertEqual(f['level'], 'warn')

    def test_bridge_missing_present_name(self):
        """Hook has a name pain, sub has email but no name word -> bridge_missing."""
        got = meaning.check_banner(card('SP', {'hook': 'A scam text used my full name.',
                                               'subtext': 'PersProtect showed which leaks had my email.',
                                               'cta': 'See what leaked'}))
        rules = [f['rule'] for f in got]
        self.assertIn('bridge_missing', rules)

    # --- ABSENT cases ---
    def test_bridge_missing_absent_number_in_sub(self):
        """Sub has 'my number' -> no bridge_missing."""
        got = meaning.check_banner(card('SP', {'hook': 'I blocked every spam caller. New ones kept calling.',
                                               'subtext': 'PersProtect showed which leaks had my email and my number.',
                                               'cta': 'See what leaked'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('bridge_missing', rules)

    def test_bridge_missing_absent_name_in_sub(self):
        """Sub has 'my name' -> no bridge_missing."""
        got = meaning.check_banner(card('SP', {'hook': 'A scam using my full name.',
                                               'subtext': 'PersProtect showed the leaks with my email and my name.',
                                               'cta': 'Check my email'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('bridge_missing', rules)

    def test_bridge_missing_absent_no_pain_in_hook(self):
        """No pain word in hook -> no bridge_missing."""
        got = meaning.check_banner(card('SP', {'hook': 'Someone tried my bank account at 2 a.m.',
                                               'subtext': 'PersProtect warned me. I changed my password.',
                                               'cta': 'Check my email'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('bridge_missing', rules)

    def test_bridge_missing_absent_no_email_in_after(self):
        """Email not said after the hook -> no bridge_missing."""
        got = meaning.check_banner(card('SP', {'hook': 'Spam calls came from new numbers.',
                                               'subtext': 'PersProtect showed where my number leaked.',
                                               'cta': 'Check my email'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('bridge_missing', rules)

    def test_bridge_missing_never_blocks(self):
        c = card('SP', {'hook': 'I blocked every spam caller. New ones kept calling.',
                        'subtext': 'PersProtect showed which leaks had my email.',
                        'cta': 'See what leaked'})
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('bridge_missing', 'block'))


class TestResultMissing(unittest.TestCase):
    """result_missing: история обрывается на шаге PersProtect, нет итога для человека."""

    def test_result_missing_present(self):
        """Story has result, after has PersProtect but no result word -> result_missing."""
        c = {'id': 'x', 'mode': 'A', 'ref_market': 'other', 'directions': [{
            'd': 'SP', 'hook_type': 'situational', 'motivation': 'curiosity',
            'story': {'result': 'I knew where my details came from and changed my passwords.'},
            'lines': {'hook': 'A scam text used my full name.',
                      'subtext': 'PersProtect showed the leaks with my email and my name.',
                      'cta': 'See what leaked'},
        }]}
        got = meaning.check_banner(c)
        rules = [f['rule'] for f in got]
        self.assertIn('result_missing', rules)

    def test_result_missing_absent_result_word_in_after(self):
        """After has 'now know' (RESULT_RE) -> no result_missing."""
        c = {'id': 'x', 'mode': 'A', 'ref_market': 'other', 'directions': [{
            'd': 'SP', 'hook_type': 'situational', 'motivation': 'curiosity',
            'story': {'result': 'I knew where my details came from and changed my passwords.'},
            'lines': {'hook': 'A scam text used my full name.',
                      'subtext': 'PersProtect showed the leaks with my name. Now I know why.',
                      'cta': 'See what leaked'},
        }]}
        got = meaning.check_banner(c)
        rules = [f['rule'] for f in got]
        self.assertNotIn('result_missing', rules)

    def test_result_missing_absent_result_in_after(self):
        """After repeats the result words -> no result_missing."""
        c = {'id': 'x', 'mode': 'A', 'ref_market': 'other', 'directions': [{
            'd': 'SP', 'hook_type': 'situational', 'motivation': 'curiosity',
            'story': {'result': 'I changed my password in time.'},
            'lines': {'hook': 'A scam text used my full name.',
                      'subtext': 'PersProtect warned me. I changed it in time.',
                      'cta': 'Check my email'},
        }]}
        got = meaning.check_banner(c)
        rules = [f['rule'] for f in got]
        self.assertNotIn('result_missing', rules)

    def test_result_missing_absent_no_story(self):
        """No story at all -> never result_missing (old cards)."""
        got = meaning.check_banner(card('SP', {'hook': 'A scam text used my full name.',
                                               'subtext': 'PersProtect showed the leaks with my email.',
                                               'cta': 'See what leaked'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('result_missing', rules)

    def test_result_missing_never_blocks(self):
        c = {'id': 'x', 'mode': 'A', 'ref_market': 'other', 'directions': [{
            'd': 'SP', 'hook_type': 'situational', 'motivation': 'curiosity',
            'story': {'result': 'I knew where my details came from and changed my passwords.'},
            'lines': {'hook': 'A scam text used my full name.',
                      'subtext': 'PersProtect showed the leaks with my email and my name.',
                      'cta': 'See what leaked'},
        }]}
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('result_missing', 'block'))


class TestNoPerson(unittest.TestCase):
    """no_person: в первой строке нет слов человека."""

    def test_no_person_present(self):
        """Hook has no person word -> no_person."""
        got = meaning.check_banner(card('SP', {'hook': 'One breach letter is rarely the only leak.',
                                               'subtext': 'PersProtect shows which leaks had your email.',
                                               'cta': 'See what leaked'}))
        rules = [f['rule'] for f in got]
        self.assertIn('no_person', rules)

    def test_no_person_absent_with_my(self):
        """Hook has 'my' -> no_person absent."""
        got = meaning.check_banner(card('SP', {'hook': 'A scam text used my full name.',
                                               'subtext': 'PersProtect showed the leaks that had it.',
                                               'cta': 'Check my email'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('no_person', rules)

    def test_no_person_absent_with_mum(self):
        """Hook has 'Mum' -> no_person absent."""
        got = meaning.check_banner(card('SP', {'hook': 'Mum nearly paid £800 to a fake shop.',
                                               'cta': 'Check her email'}))
        rules = [f['rule'] for f in got]
        self.assertNotIn('no_person', rules)

    def test_no_person_never_blocks(self):
        c = card('SP', {'hook': 'One breach letter is rarely the only leak.',
                        'subtext': 'PersProtect shows which leaks had your email.',
                        'cta': 'See what leaked'})
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('no_person', 'block'))


class TestItUnanchored(unittest.TestCase):
    """it_unanchored: «it» во второй строке без явного предмета."""

    def test_it_unanchored_present_leaks_that_had_it(self):
        """Subtext 'PersProtect showed the leaks that had it.' -> it_unanchored."""
        got = plain(meaning.check_banner(card('SP', {'hook': 'A scam text used my full name.',
                                                     'subtext': 'PersProtect showed the leaks that had it.',
                                                     'cta': 'Check my email'})))
        self.assertIn('it_unanchored', [f['rule'] for f in got])

    def test_it_unanchored_present_i_fixed_it(self):
        """Subtext 'PersProtect showed which leaks had my email. I fixed it first.' -> it_unanchored."""
        got = plain(meaning.check_banner(card('SP', {'hook': 'Someone tried my bank account.',
                                                     'subtext': 'PersProtect showed which leaks had my email. I fixed it first.',
                                                     'cta': 'Check my email'})))
        self.assertIn('it_unanchored', [f['rule'] for f in got])

    def test_it_unanchored_absent_no_it_in_after(self):
        """No 'it' in subtext -> absent."""
        got = plain(meaning.check_banner(card('SP', {'hook': 'A scam text used my full name.',
                                                     'subtext': 'PersProtect warned me. I changed my password in time.',
                                                     'cta': 'Check my email'})))
        self.assertNotIn('it_unanchored', [f['rule'] for f in got])

    def test_it_unanchored_absent_only_in_hook(self):
        """"it" only in the hook -> absent."""
        got = plain(meaning.check_banner(card('SP', {'hook': 'It came at night: a scam text with my full name.',
                                                     'subtext': 'PersProtect showed which leaks had my email.',
                                                     'cta': 'Check my email'})))
        self.assertNotIn('it_unanchored', [f['rule'] for f in got])

    def test_it_unanchored_never_blocks(self):
        """it_unanchored is always warn, never block."""
        c = card('SP', {'hook': 'A scam text used my full name.',
                        'subtext': 'PersProtect showed the leaks that had it.',
                        'cta': 'Check my email'})
        for f in meaning.check_banner(c):
            self.assertNotEqual((f['rule'], f['level']), ('it_unanchored', 'block'))


class TestDraftPromptGeo(unittest.TestCase):
    """draft_prompt с параметром geo."""

    def test_geo_appends_block(self):
        try:
            data = meaning.load(None)
        except (OSError, ValueError):
            data = {'cases': [], 'defects': {}, 'decisions': []}
        with_geo = meaning.draft_prompt(data, 'REF', geo='WW')
        self.assertIn('## Target audience', with_geo)
        self.assertIn('Every direction is for: WW.', with_geo)

    def test_no_geo_no_block(self):
        try:
            data = meaning.load(None)
        except (OSError, ValueError):
            data = {'cases': [], 'defects': {}, 'decisions': []}
        no_geo = meaning.draft_prompt(data, 'REF')
        self.assertNotIn('## Target audience', no_geo)
        empty_geo = meaning.draft_prompt(data, 'REF', geo='')
        self.assertEqual(no_geo, empty_geo)


class TestPromptBlock25_26(unittest.TestCase):
    def run_prompt(self, v2_text):
        tmp = Path(tempfile.mkdtemp(prefix='meaning-plain-'))
        try:
            v2 = tmp / 'DOSSIER.md'
            v2.write_text(v2_text, encoding='utf-8', newline='\n')
            old = os.environ.get('FACTORY_DOSSIER')
            try:
                os.environ['FACTORY_DOSSIER'] = str(v2)
                clear_dossier_caches()
                return dossier.prompt_block()
            finally:
                if old is None:
                    os.environ.pop('FACTORY_DOSSIER', None)
                else:
                    os.environ['FACTORY_DOSSIER'] = old
                clear_dossier_caches()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_sections_25_26_appear(self):
        block = self.run_prompt(S19 + S25_S26)
        self.assertIn('Dossier v2', block)
        self.assertIn('Product for copywriters (§25)', block)
        self.assertIn('25.1', block)
        self.assertIn('The person gets removal requests sent for them.', block)
        self.assertIn('Situations and honest bridges (§26)', block)
        self.assertIn('| ID |', block)
        self.assertIn('| S1 |', block)
        self.assertIn('Whole stories in 12 words (§27)', block)
        self.assertIn('Moment, PersProtect', block)
        self.assertIn('What to take next outside the US (§28)', block)
        self.assertIn('| S2 | A scam text uses your full name |', block)
        self.assertIn('1. Take the top rows first.', block)

    def test_without_25_26_27_nothing_new(self):
        block = self.run_prompt(S19)
        self.assertIn('Dossier v2', block)
        self.assertNotIn('§25', block)
        self.assertNotIn('§26', block)
        self.assertNotIn('§27', block)
        self.assertNotIn('§28', block)
        self.assertNotIn('§29', block)


S29 = """
## 29. Live topics outside the US: UK, Canada, Australia (checked 09.11.2026)

**Rules:** a country row only for an ad for that country; a worldwide ad takes rows marked all or the universal shape.

| # | Topic | For country | Use in ad |
|---|---|---|---|
| T1 | Royal Mail parcel text fake | all | Scam text with your name — response: check your email for leaks |
| T2 | Canada Post / Purolator text fake | CA | Parcel text with a link — response: check your email for leaks |

**For a worldwide ad now:** use only the universal shape: «A scam text uses your details — check your email for leaks.»
"""


class TestPromptBlock29(unittest.TestCase):
    """§29 tests next to the §28 ones, using the same fixture approach."""

    def run_prompt(self, v2_text):
        tmp = Path(tempfile.mkdtemp(prefix='meaning-plain-'))
        try:
            v2 = tmp / 'DOSSIER.md'
            v2.write_text(v2_text, encoding='utf-8', newline='\n')
            old = os.environ.get('FACTORY_DOSSIER')
            try:
                os.environ['FACTORY_DOSSIER'] = str(v2)
                clear_dossier_caches()
                return dossier.prompt_block()
            finally:
                if old is None:
                    os.environ.pop('FACTORY_DOSSIER', None)
                else:
                    os.environ['FACTORY_DOSSIER'] = old
                clear_dossier_caches()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_section_29_appears(self):
        """With a fixture dossier that has §29: prompt_block contains the heading, rows, rules and worldwide line."""
        block = self.run_prompt(S19 + S25_S26 + S29)
        self.assertIn('What to take next outside the US (§28)', block)
        self.assertIn('Live topics outside the US (§29)', block)
        self.assertIn('T1 | Royal Mail parcel text fake', block)
        self.assertIn('T2 | Canada Post / Purolator text fake', block)
        self.assertIn('**Rules:**', block)
        self.assertIn('**For a worldwide ad now:**', block)
        # Order: §28 heading before §29 heading
        self.assertLess(block.index('§28'), block.index('§29'))

    def test_without_29_nothing_new(self):
        """With a fixture that has no §29: the heading is absent and the output for §28 is unchanged."""
        block = self.run_prompt(S19 + S25_S26)
        self.assertIn('What to take next outside the US (§28)', block)
        self.assertNotIn('§29', block)

    def test_real_dossier_has_t12(self):
        """With the real dossier (skip if it is not v2 or has no '## 29.'): the block contains '| T12 |'."""
        if not dossier.is_v2():
            self.skipTest('dossier is not v2')
        body = dossier.text()
        if '## 29.' not in body:
            self.skipTest('dossier has no §29')
        block = dossier.prompt_block()
        self.assertIn('| T12 |', block)


if __name__ == '__main__':
    unittest.main()