import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from factory.dossier_import import AGE_PATTERNS, VIEWER_PATTERNS, SITE_PATTERN
from factory.lint import cmd_lint, lint_batch, lint_item

REAL = json.loads((Path(__file__).resolve().parents[1] / 'presets' / 'guardrails.json').read_text(encoding='utf-8'))
GUARDS = {'forbidden_words': ['really', 'digital footprint', '100%', '#1'],
          'age_callout_patterns': AGE_PATTERNS, 'viewer_fact_patterns': VIEWER_PATTERNS,
          'site_count_pattern': SITE_PATTERN,
          'outcome_patterns': REAL['outcome_patterns'], 'removal_fact_patterns': REAL['removal_fact_patterns']}


class LintTests(unittest.TestCase):
    def rules(self, text, meta=None, field='hook'):
        return {i['rule']: i['level'] for i in lint_item({field: text}, meta, GUARDS)}

    def test_forbidden_words_and_boundaries(self):
        'L0.11'
        self.assertEqual(self.rules('REALLY a digital footprint')['forbidden_words'], 'block')
        self.assertNotIn('forbidden_words', self.rules('unreally'))
        self.assertIn('forbidden_words', self.rules('digital footprints'), 'plurals are the same banned word')
        self.assertIn('forbidden_words', self.rules('100% protection, #1'))
        for signal in ('winner', 'signal', 'test'):
            self.assertEqual(self.rules('really', {'signal': signal})['forbidden_words'], 'warn')
            self.assertEqual(self.rules('really', {'signal': signal}, 'sub')['forbidden_words'], 'block')
        self.assertEqual(self.rules('really', {'signal': 'dossier'})['forbidden_words'], 'block')
        self.assertNotIn('block', self.rules('HOW TO GET RID OF SPAM CALLS', {'signal': 'winner'}).values())

    def test_site_count(self):
        for text in ('499 sites', '500+ brokers', '47 websites'):
            self.assertEqual(self.rules(text)['site_count'], 'block')
        self.assertNotIn('site_count', self.rules('sites that sell numbers'))

    def test_owner_ok_downgrades_to_warn(self):
        """Max 06.11.2026 (документ на согласование): 499/500 и «звонки прекратятся» разрешены — линт предупреждает, а не блокирует."""
        guards = dict(GUARDS, forbidden_words=GUARDS['forbidden_words'] + ['calls will stop', '499'],
                      owner_ok={'rules': ['site_count', 'outcome_promise'], 'words': ['calls will stop', '499']})
        got = {i['rule']: i['level'] for i in lint_item({'hook': 'Removed from 499 sites. Spam calls will stop.'}, None, guards)}
        self.assertEqual((got['site_count'], got['outcome_promise'], got['forbidden_words']), ('warn', 'warn', 'warn'))
        self.assertEqual(self.rules('499 sites')['site_count'], 'block')   # без owner_ok — как раньше
        self.assertEqual({i['rule']: i['level'] for i in lint_item({'hook': 'REALLY'}, None, guards)}['forbidden_words'], 'block')
        self.assertEqual(set(REAL['owner_ok']['rules']), {'site_count', 'outcome_promise'})
        self.assertNotIn('500+', REAL['forbidden_claims'])

    def test_age(self):
        for text in ('WOMEN AGED 55+', 'men 60+', 'people 45 +', 'adults 60+', 'Americans 65+', 'seniors', 'elderly'):
            self.assertEqual(self.rules(text, {'signal': 'winner'})['age_callout'], 'block')
        self.assertNotIn('age_callout', self.rules('People who keep one number'))

    def test_viewer_facts(self):
        for text in ("You've been hacked", 'You have been scammed', 'You were scammed',
                     'Your number is on a list', 'Your address is listed', 'Your data is for sale', 'You’ve been hacked'):
            self.assertEqual(self.rules(text)['viewer_fact'], 'block')
        self.assertNotIn('viewer_fact', self.rules('Your number may be listed'))

    def test_free_removal_and_distance(self):
        for text in ('Free data removal', 'Remove your data for free', 'Free ' + 'word ' * 7 + 'removal',
                     'Free check of your email; removal requests with a paid plan'):
            self.assertEqual(self.rules(text)['free_removal'], 'block', text)
        self.assertIn('free_removal', self.rules('Free ' + 'word ' * 8 + 'removal'), 'same sentence, whatever the distance')
        self.assertNotIn('free_removal', self.rules('Free email check'))
        self.assertIn('free_removal', self.rules('Take the free check. Removal requests filed for you.'), 'free and removal in one string')
        self.assertNotIn('free_removal', self.rules('Removal requests are not free.'), 'a denial passes')

    def test_medicare_requires_both_conditions_for_every_mention(self):
        for text in ('Medicare calls', "'Medicare' calls", 'Fake Medicare calls', "fake 'Medicare' then Medicare calls",
                     "Fake 'Medicare' coverage protects your identity.", "A fake 'Medicare' card"):
            self.assertEqual(self.rules(text)['medicare'], 'block', text)
        for text in ("Fake 'Medicare' calls", 'Fake "Medicare" calls', "Fake incoming 'Medicare' calls", 'fake “Medicare” calls',
                     "Fake calls from 'Medicare' again?", "Fake incoming new 'Medicare' calls"):
            self.assertNotIn('medicare', self.rules(text), text)

    def test_scan(self):
        for text in ('Scan your number', 'Scanning phone numbers', 'Address scan', 'Scanned addresses'):
            self.assertEqual(self.rules(text)['phone_address_scan'], 'block')
        self.assertNotIn('phone_address_scan', self.rules('Scan your email for breaches'))

    def test_data_brokers(self):
        for text in ('Data broker', 'data brokers'):
            self.assertEqual(self.rules(text)['data_broker'], 'block', 'jargon in a headline blocks')
            self.assertEqual(self.rules(text, {'signal': 'winner'})['data_broker'], 'warn', 'a proven hook only warns')
            self.assertEqual(self.rules(text, field='sub')['data_broker'], 'warn')
        self.assertNotIn('data_broker', self.rules('Sites that sell your number'))

    def test_no_disclaimer_is_ever_asked_for(self):
        """Max 02.10.2026: creatives carry no disclaimer line, so an exposure hook without one is not a finding."""
        self.assertEqual(self.rules('Address search', {'exposure_rule': True}), {})

    def test_removal_fact(self):
        for text in ('It removes your data', 'We remove your listings', 'We take your number off the lists.', 'Your listing is gone.',
                     'Removed from the sites that sell it.'):
            self.assertEqual(self.rules(text)['removal_fact'], 'block', text)
        for text in ('We send removal requests', 'We remove the hassle of filing opt-out requests.', 'We ask the sites to take it down.'):
            self.assertNotIn('removal_fact', self.rules(text), text)

    def test_every_rendered_slot(self):
        for field in ('hook', 'sub', 'story', 'cta', 'labels'):
            for value in ('really', ['safe', 'really']):
                findings = [f for f in lint_item({field: value}, None, GUARDS) if f['rule'] != 'dramatization']   # a story without its label is its own finding
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0]['where'], field + ('[1]' if isinstance(value, list) else ''))
                self.assertEqual(set(findings[0]), {'level', 'rule', 'where', 'text', 'fix'})
        self.assertEqual(lint_item({'prompt': 'really'}, None, GUARDS), [])

    def test_batch_and_command_exit_codes(self):
        batch = {'guardrails': GUARDS, 'hooks': [{'text': 'really', 'signal': 'winner'}],
                 'items': [{'id': 'a', 'copy': {'hook': 'really'}},
                           {'id': 'b', 'copy': {'story': ['really']}}]}
        result = lint_batch(batch)
        self.assertEqual((result['blocks'], result['warnings']), (1, 1))   # item b: banned word; disclosure is optional
        self.assertEqual(result['items'][0]['id'], 'a')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'batch.json'
            path.write_text(json.dumps(batch), encoding='utf-8')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cmd_lint(SimpleNamespace(batch=tmp)), 2)
            self.assertIn('b · block · forbidden_words · really', out.getvalue())
            batch['items'].pop()
            path.write_text(json.dumps(batch), encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cmd_lint(SimpleNamespace(batch=path)), 0)
