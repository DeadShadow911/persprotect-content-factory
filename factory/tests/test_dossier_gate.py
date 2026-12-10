# -*- coding: utf-8 -*-
"""Досье второй версии и обязательная карточка смысла перед генерацией (решение Max 06.11.2026).

Проверяет: таблицу обещаний §19 и ссылки на досье в dossier.py, правило check_dossier в карточке смысла, проверку send_gate
перед gen и vif submit, проверку у самих исполнителей (require_sent), вставку досье в задание модели (на первой версии
задание то же байт в байт). Находки ревью Codex 06.11.2026 — отдельными тестами."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
FACTORY = HERE.parent
sys.path.insert(0, str(FACTORY))

import dossier as DS  # noqa: E402
import meaning as M  # noqa: E402

V1 = DS.DEFAULT_V1 if DS.DEFAULT_V1.is_file() else (FACTORY / 'review-evidence-2026-10-02' / 'third-pass-dossier-snapshot-20261002.md')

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
S22 = """## 22. Directions

### SP — Spam calls
- **Sells now:** most money.
- **Scene:** a tired person.

### LK — Leaks
- **Sells now:** little.
"""
S23 = """## 23. Bundles

### L1 — Spam bundle
- **Direction:** SP
- **Chain:** blocking → lists → check

### L2 — Leak bundle
- **Direction:** LK
- **Chain:** letter → check
"""


def card(**over):
    entry = {'d': 'SP', 'why_fits': 'x', 'offer_because': 'x', 'scene': 'x', 'quiz': '/ab/quiz-i-spam', 'first_screen': 'x',
             'hook_type': 'statement-reversal', 'motivation': 'self_recognition',
             'lines': {'hook': 'Real friends tell you:', 'big': 'Stop blocking spam calls.', 'cta': 'Do this first'},
             'dossier': ['A1', 'P1', 'L1', 'PR01']}
    entry.update(over.pop('entry', {}))
    base = {'id': 'c1', 'status': 'draft', 'title': 't', 'ref_image': 'r.jpg', 'ref_text': 'REF', 'why_text': 'x', 'how_it_works': 'x',
            'why_picture': 'x', 'offer': 'x', 'ours': 'x', 'mode': 'A', 'ref_market': 'other', 'must_keep': ['x'], 'evidence': [],
            'directions': [entry], 'not_taken': [{'d': d, 'why': 'нет'} for d in M.DIRECTIONS if d != entry['d']], 'old': {}, 'question': ''}
    base.update(over)
    return base


class DossierV2Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='dossier-v2-'))
        v2 = self.tmp / 'DOSSIER-v2.md'
        v2.write_text(V1.read_text(encoding='utf-8').rstrip() + '\n\n' + S19 + '\n' + S22 + '\n' + S23, encoding='utf-8', newline='\n')
        self.v2 = v2
        self.env = patch.dict(os.environ, FACTORY_DOSSIER=str(v2))
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def variant(self, name, old, new):
        f = self.tmp / name
        text = self.v2.read_text(encoding='utf-8')
        self.assertIn(old, text)
        f.write_text(text.replace(old, new), encoding='utf-8', newline='\n')
        return f


@unittest.skipUnless(V1.is_file(), 'нет файла досье')
class TestFirstVersionUnchanged(unittest.TestCase):
    def test_v1_has_no_promises_and_no_block(self):
        with patch.dict(os.environ, FACTORY_DOSSIER=str(V1)):
            self.assertEqual(DS.promises(), [])
            self.assertFalse(DS.is_v2())
            self.assertEqual(DS.prompt_block(), '')
            self.assertEqual(M.check_dossier(card(entry={'dossier': []})), [])
            # ревью 06.11: и сама функция на первой версии ничего не находит, даже со страной вне США
            self.assertEqual(DS.promise_findings('We send removal requests to the sites.', 'CA', require_geo=True), [])

    def test_prompt_byte_identical_on_v1(self):
        """Задание на первой версии совпадает байт в байт с заданием из шаблона без двух мест для досье."""
        root = Path(tempfile.mkdtemp(prefix='meaning-root-'))
        try:
            shutil.copytree(FACTORY / 'presets', root / 'presets')
            tpl = (root / 'presets' / 'meaning_read.md').read_text(encoding='utf-8')
            self.assertIn('{{DOSSIER}}\n\n', tpl)
            self.assertIn('{{DOSSIER_KEYS}}', tpl)
            stripped = root / 'stripped'
            shutil.copytree(root / 'presets', stripped / 'presets')
            (stripped / 'presets' / 'meaning_read.md').write_text(tpl.replace('{{DOSSIER}}\n\n', '').replace('{{DOSSIER_KEYS}}', ''),
                                                                 encoding='utf-8', newline='\n')
            with patch.dict(os.environ, FACTORY_DOSSIER=str(V1)):
                data = M.load(root)
                self.assertEqual(M.draft_prompt(data, 'REF TEXT', root=root), M.draft_prompt(data, 'REF TEXT', root=stripped))
        finally:
            shutil.rmtree(root, ignore_errors=True)


@unittest.skipUnless(V1.is_file(), 'нет файла досье')
class TestPromiseTable(DossierV2Base):
    def test_rows_and_refs(self):
        rows = DS.promises()
        self.assertEqual([r['id'] for r in rows], ['PR01', 'PR02', 'PR03', 'PR05', 'PR06', 'PR11'])
        self.assertIn(r'\b(?:every|each)\s+30\s+days\b', rows[2]['never'])  # \| в клетке — это |
        refs = DS.refs()
        self.assertEqual(refs['L'], {'L1', 'L2'})
        self.assertEqual(refs['D'], {'SP', 'LK'})
        self.assertIn('A24', refs['A'])
        self.assertEqual({b['id']: b['directions'] for b in DS.bundles()}, {'L1': ['SP'], 'L2': ['LK']})

    def test_findings(self):
        found = DS.promise_findings('We re-check, every 30 days. Our app flags texts.')
        self.assertEqual([(f['rule'], f['level']) for f in found], [('promise_PR03', 'block'), ('promise_PR06', 'warn')])
        self.assertEqual(DS.promise_findings('We keep checking.'), [])
        self.assertEqual([f['rule'] for f in DS.promise_findings('We check monthly.')], ['promise_PR03'])

    def test_negation_passes(self):
        self.assertEqual(DS.promise_findings('We never promise that calls will stop.'), [])
        self.assertEqual([f['rule'] for f in DS.promise_findings('Your calls will stop.')], ['promise_PR05'])

    def test_negation_of_something_else_does_not_pass(self):
        self.assertEqual([f['rule'] for f in DS.promise_findings("Don't worry, your calls will stop.")], ['promise_PR05'])
        self.assertEqual([f['rule'] for f in DS.promise_findings("We don't just check monthly, we also send alerts.")], ['promise_PR03'])
        self.assertEqual([f['rule'] for f in DS.promise_findings('Not only will the calls stop, you get alerts.')], ['promise_PR05'])

    def test_geo(self):
        removal = 'We ask the sites that sell your number to take it down.'
        for geo in (['AU'], 'Canada', 'DE', 'AU+CA', 'United Kingdom'):
            self.assertEqual([f['rule'] for f in DS.promise_findings(removal, geo)], ['promise_geo'], geo)
        self.assertIn('PR11', DS.promise_findings(removal, 'CA')[0]['fix'])
        self.assertEqual(DS.promise_findings(removal, 'US'), [])
        self.assertEqual(DS.promise_findings(removal, 'USA'), [])
        self.assertEqual(DS.promise_findings(removal), [])
        self.assertEqual([f['rule'] for f in DS.promise_findings(removal, require_geo=True)], ['promise_geo_missing'])
        self.assertEqual([f['rule'] for f in DS.promise_findings('We send removal requests.', 'Canada')], ['promise_geo'])
        self.assertEqual(DS.promise_findings('Delete suspicious texts.', 'CA', require_geo=True), [])
        self.assertEqual(DS.promise_findings('Delete suspicious texts from numbers you do not know.', 'CA', require_geo=True), [])
        self.assertEqual(DS.promise_findings('Take your phone off silent.', 'CA', require_geo=True), [])
        self.assertEqual([f['rule'] for f in DS.promise_findings('We take your number off the lists.', 'CA')], ['promise_geo'])
        self.assertEqual([f['rule'] for f in DS.promise_findings('Get your address off people-search sites.', 'GB')], ['promise_geo'])
        self.assertEqual(DS.promise_findings("We don't remove anything from the dark web.", 'CA'), [])

    def test_geo_calls(self):
        """promise_geo_calls blocks calls/texts promises outside the US; US/None passes."""
        # Must contain promise_geo_calls for non-US geo
        for text, geo in [
            ("PersProtect stops spam calls in the UK.", 'GB'),
            ("We block scam texts for you.", ['AU']),
            ("After the quiz, the calls stopped.", 'Canada'),
            ("No more spam calls.", 'WW'),
            ("Fewer scam calls within weeks.", 'GB'),
        ]:
            rules = [f['rule'] for f in DS.promise_findings(text, geo)]
            self.assertIn('promise_geo_calls', rules, f'{text!r} geo={geo!r}')
        # Must NOT contain promise_geo_calls for negated / false positives
        for text, geo in [
            ("I blocked spam caller after caller.", 'GB'),
            ("Blocking doesn't stop the calls.", 'GB'),
            ("The calls just won't stop.", 'GB'),
            ("We never promise that calls will stop.", 'GB'),
            ("See which leaks your email is in.", 'GB'),
        ]:
            rules = [f['rule'] for f in DS.promise_findings(text, geo)]
            self.assertNotIn('promise_geo_calls', rules, f'{text!r} geo={geo!r}')
        # US passes without promise_geo_calls
        rules = [f['rule'] for f in DS.promise_findings("PersProtect stops spam calls.", 'US')]
        self.assertNotIn('promise_geo_calls', rules)
        # No geo passes without promise_geo_calls
        rules = [f['rule'] for f in DS.promise_findings("Your calls will stop.")]
        self.assertNotIn('promise_geo_calls', rules)

    def test_broken_table_refuses(self):
        cases = [self.variant('status.md', '| unknown |', '| maybe |'),
                 self.variant('regex.md', r'`\bour\s+app\b`', '`(unclosed`'),
                 self.variant('pipe.md', '| not in the store |', '| not | in the store |'),
                 self.variant('norows.md', '| PR01 |', 'PR01 |')]
        for broken in cases:
            with patch.dict(os.environ, FACTORY_DOSSIER=str(broken)):
                with self.assertRaises(ValueError, msg=broken.name):
                    DS.promises()
                self.assertEqual([f['rule'] for f in M.check_dossier(card())], ['dossier_unreadable'], broken.name)
                with self.assertRaises(ValueError, msg=broken.name):
                    M.draft_prompt(M.load(), 'REF')

    def test_indented_rows_still_read(self):
        text = self.v2.read_text(encoding='utf-8').replace('\n| PR', '\n  | PR').replace('\n## 19.', '\n  ## 19.')
        f = self.tmp / 'indent.md'
        f.write_text(text, encoding='utf-8', newline='\n')
        with patch.dict(os.environ, FACTORY_DOSSIER=str(f)):
            self.assertEqual(len(DS.promises()), 6)
            self.assertTrue(DS.is_v2())

    def test_file_change_is_read_again(self):
        self.assertEqual(DS.promise_findings('We keep checking.'), [])
        text = self.v2.read_text(encoding='utf-8').replace('| PR01 | Free check of your email. | ok | all | — |',
                                                           '| PR01 | Free check of your email. | no | all | `\\bkeep\\s+checking\\b` |')
        time.sleep(0.01)
        self.v2.write_text(text + '\n', encoding='utf-8', newline='\n')
        self.assertEqual([f['rule'] for f in DS.promise_findings('We keep checking.')], ['promise_PR01'])

    def test_prompt_block_has_promises_and_sections(self):
        block = DS.prompt_block()
        for part in ('PR03 [unknown', 'Direction passports', '### SP', 'L1', 'dossier', 'Sells now', 'Chain'):
            self.assertIn(part, block)
        self.assertNotIn('Scene', block)  # из паспорта в задание идут только главные строки
        got = M.draft_prompt(M.load(), 'REF TEXT')
        self.assertIn('Dossier v2', got)
        self.assertIn('`dossier` (the list of dossier ids', got)
        self.assertNotIn('{{DOSSIER', got)


@unittest.skipUnless(V1.is_file(), 'нет файла досье')
class TestCardNeedsDossier(DossierV2Base):
    def rules(self, c):
        return [(f['rule'], f['level']) for f in M.check_dossier(c)]

    def test_complete_refs_pass(self):
        self.assertEqual(self.rules(card()), [])

    def test_missing_list(self):
        self.assertIn(('dossier_missing', 'block'), self.rules(card(entry={'dossier': []})))

    def test_missing_kinds(self):
        got = M.check_dossier(card(entry={'dossier': ['A1']}))
        self.assertEqual([f['rule'] for f in got], ['dossier_missing'])
        for word in ('персона', 'обещание', 'связка'):
            self.assertIn(word, got[0]['text'])

    def test_bundle_must_be_of_this_direction(self):
        got = self.rules(card(entry={'d': 'LK', 'dossier': ['A13', 'P3', 'L1', 'PR01']}))
        self.assertIn(('dossier_wrong_direction', 'block'), got)
        self.assertIn(('dossier_missing', 'block'), got)

    def test_bundle_needed_only_where_a_bundle_exists(self):
        self.assertEqual(self.rules(card(entry={'d': 'SC', 'dossier': ['A10', 'P2', 'PR01']})), [])

    def test_unknown_ids(self):
        self.assertIn(('dossier_unknown', 'block'), self.rules(card(entry={'dossier': ['A1', 'P1', 'L1', 'PR01', 'A99', 'PR77', 'zzz']})))

    def test_promise_in_lines(self):
        c = card(entry={'lines': {'hook': 'We re-check every 30 days.', 'cta': 'See why'}})
        self.assertIn(('promise_PR03', 'block'), self.rules(c))

    def test_geo_on_card_and_missing_geo(self):
        lines = {'hook': 'We ask the sites that sell your number to take it down.', 'cta': 'See why'}
        self.assertIn(('promise_geo', 'block'), self.rules(card(geo=['GB'], entry={'lines': lines})))
        self.assertIn(('promise_geo_missing', 'block'), self.rules(card(entry={'lines': lines})))
        self.assertEqual(self.rules(card(entry={'lines': lines, 'geo': 'US', 'dossier': ['A1', 'P1', 'L1', 'PR01', 'PR02']})), [])

    def test_claim_needs_its_own_promise(self):
        lines = {'hook': 'We send removal requests to the sites that sell your number.', 'cta': 'See why'}
        got = self.rules(card(entry={'lines': lines, 'geo': 'US', 'dossier': ['A1', 'P1', 'L1', 'PR01']}))
        self.assertIn(('dossier_claim_unlinked', 'block'), got)
        self.assertEqual(self.rules(card(entry={'lines': lines, 'geo': 'US', 'dossier': ['A1', 'P1', 'L1', 'PR02']})), [])

    def test_check_card_carries_dossier_rules(self):
        self.assertIn('dossier_missing', {f['rule'] for f in M.check_card(card(entry={'dossier': []}))})


@unittest.skipUnless(V1.is_file(), 'нет файла досье')
class TestSendGate(DossierV2Base):
    def setUp(self):
        super().setUp()
        self.root = self.tmp / 'root'
        (self.root / 'presets').mkdir(parents=True)
        for name in ('meaning_cases.json', 'meaning_defects.json', 'meaning_decisions.json', 'guardrails.json', 'banner_rules.json'):
            shutil.copy(FACTORY / 'presets' / name, self.root / 'presets' / name)
        good, bad = card(id='good'), card(id='bad', entry={'dossier': []})
        (self.root / 'presets' / 'meaning_cards.json').write_text(json.dumps({'cards': [good, bad]}, ensure_ascii=False), encoding='utf-8')

    def batch(self, name, created, items=None, **extra):
        bdir = self.tmp / name
        bdir.mkdir()
        (bdir / 'batch.json').write_text(json.dumps(dict({'batch_id': name, 'created': created, 'items': items or []}, **extra)),
                                         encoding='utf-8')
        return bdir

    def test_old_batch_is_exempt(self):
        self.assertIn('exempt', M._send_gate_checked(self.batch('old', '2026-11-05T21:00:00+03:00'), root=self.root))

    def test_bad_date_is_not_exempt(self):
        for i, created in enumerate(('06.11.2026', '0', '', 'yesterday')):
            with self.assertRaises(ValueError, msg=created):
                M._send_gate_checked(self.batch(f'bad{i}', created), root=self.root)

    def test_new_batch_needs_card(self):
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('new', '2026-11-06T10:00:00+03:00'), root=self.root)
        self.assertIn('--no-meaning', str(err.exception))

    def test_reason_is_recorded_and_wins_later(self):
        bdir = self.batch('why', '2026-11-06T10:00:00+03:00')
        self.assertEqual(M._send_gate_checked(bdir, no_meaning='тест', root=self.root)['no_meaning'], 'тест')
        self.assertEqual(json.loads((bdir / 'meaning.json').read_text(encoding='utf-8')), {'no_meaning': 'тест', 'checked': M.date.today().isoformat()})
        self.assertEqual(M._send_gate_checked(bdir, root=self.root)['no_meaning'], 'тест')

    def test_good_card_passes_and_is_recorded(self):
        items = [{'angle': 'spam_calls', 'copy': {'hook': 'Stop blocking spam calls.', 'cta': 'Do this first'}}]
        bdir = self.batch('ok', '2026-11-06T10:00:00+03:00', items)
        self.assertEqual(M._send_gate_checked(bdir, 'good', root=self.root)['meaning'], 'good')
        self.assertEqual(M._send_gate_checked(bdir, root=self.root)['meaning'], 'good')
        self.assertEqual(json.loads((bdir / 'batch.json').read_text(encoding='utf-8')).get('meaning'), None)  # batch.json не меняется

    def test_batch_words_are_checked_not_only_the_card(self):
        items = [{'angle': 'spam_calls', 'copy': {'hook': 'We check monthly.', 'cta': 'See why'}}]
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('words', '2026-11-06T10:00:00+03:00', items), 'good', root=self.root)
        self.assertIn('promise_PR03', str(err.exception))
        with self.assertRaises(ValueError):  # обход снимает карточку, но не таблицу обещаний
            M._send_gate_checked(self.batch('words2', '2026-11-06T10:00:00+03:00', items), no_meaning='тест', root=self.root)

    def test_batch_geo_outside_us(self):
        items = [{'angle': 'spam_calls', 'copy': {'hook': 'We ask the sites that sell your number to take it down.'}}]
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('geo', '2026-11-06T10:00:00+03:00', items, geo=['AU', 'CA', 'GB']), 'good', root=self.root)
        self.assertIn('promise_geo', str(err.exception))

    def test_batch_direction_must_be_taken_by_card(self):
        items = [{'angle': 'leaks', 'copy': {'hook': 'Your email may be in a breach.'}}]
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('dir', '2026-11-06T10:00:00+03:00', items), 'good', root=self.root)
        self.assertIn('LK', str(err.exception))

    def test_bad_card_refused(self):
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('no', '2026-11-06T10:00:00+03:00'), 'bad', root=self.root)
        self.assertIn('dossier_missing', str(err.exception))

    def test_card_from_batch_and_from_etalon(self):
        self.assertEqual(M._send_gate_checked(self.batch('b', '2026-11-06T10:00:00+03:00', meaning='good'), root=self.root)['meaning'], 'good')
        et = self.tmp / 'et'
        (et / 'out').mkdir(parents=True)
        (et / 'etalon.json').write_text(json.dumps({'meaning': 'good'}), encoding='utf-8')
        bdir = et / 'out' / 'BS-1'
        bdir.mkdir()
        (bdir / 'batch.json').write_text(json.dumps({'batch_id': 'BS-1', 'created': '2026-11-06T10:00:00+03:00', 'items': []}), encoding='utf-8')
        self.assertEqual(M._send_gate_checked(bdir, root=self.root)['meaning'], 'good')

    def test_unknown_card(self):
        with self.assertRaises(ValueError):
            M._send_gate_checked(self.batch('u', '2026-11-06T10:00:00+03:00'), 'nope', root=self.root)

    def test_executor_check_needs_a_recorded_decision(self):
        bdir = self.batch('exe', '2026-11-06T10:00:00+03:00')
        self.assertEqual(M.require_sent(bdir, root=self.root), {'skipped': 'test'})  # в тестовом процессе подменена (tests/__init__.py)
        with self.assertRaises(ValueError):
            M._require_sent_checked(bdir, root=self.root)
        M._send_gate_checked(bdir, no_meaning='тест', root=self.root)
        self.assertEqual(M._require_sent_checked(bdir, root=self.root)['no_meaning'], 'тест')

    def test_production_has_no_switch(self):
        """Ревью 06.11 (N1): в рабочем коде нет выключателя через переменную окружения."""
        src = (FACTORY / 'meaning.py').read_text(encoding='utf-8')
        self.assertNotIn('FACTORY_TEST_SKIP_MEANING_GATE', src)
        with patch.dict(os.environ, {'FACTORY_TEST_SKIP_MEANING_GATE': '1'}):
            with self.assertRaises(ValueError):
                M._require_sent_checked(self.batch('sw', '2026-11-06T10:00:00+03:00'), root=self.root)

    def test_junk_after_a_valid_date_is_not_exempt(self):
        with self.assertRaises(ValueError):
            M._send_gate_checked(self.batch('junk', '2026-11-05junk'), root=self.root)

    def test_words_inside_the_prompt_and_copy_lines(self):
        for i, item in enumerate(({'angle': 'spam_calls', 'prompt': 'A poster. Render exactly: We check monthly.'},
                                  {'angle': 'spam_calls', 'prompt': 'A sign that says "We check monthly."'},
                                  {'angle': 'spam_calls', 'copy_lines': ['We check monthly.']},
                                  {'angle': 'spam_calls', 'params': {'dialogue': 'We check monthly.'}})):
            with self.assertRaises(ValueError, msg=str(item)):
                M._send_gate_checked(self.batch(f'pr{i}', '2026-11-06T10:00:00+03:00', [item]), 'good', root=self.root)
        ok = {'angle': 'spam_calls', 'prompt': 'A tired woman on a beach. No words, letters, numbers or logos anywhere. No text of any kind.'}
        self.assertEqual(M._send_gate_checked(self.batch('prok', '2026-11-06T10:00:00+03:00', [ok]), 'good', root=self.root)['meaning'], 'good')

    def test_bypass_still_needs_an_audience_for_removal(self):
        items = [{'angle': 'spam_calls', 'copy': {'hook': 'We send removal requests to the sites that sell your number.'}}]
        with self.assertRaises(ValueError) as err:
            M._send_gate_checked(self.batch('byp', '2026-11-06T10:00:00+03:00', items), no_meaning='тест', root=self.root)
        self.assertIn('promise_geo_missing', str(err.exception))
        rec = M._send_gate_checked(self.batch('byp2', '2026-11-06T10:00:00+03:00', items), no_meaning='тест', geo='US', root=self.root)
        self.assertEqual(rec['geo'], ['US'])
        with self.assertRaises(ValueError):
            M._send_gate_checked(self.batch('byp3', '2026-11-06T10:00:00+03:00', items), no_meaning='тест', geo='AU,CA,GB', root=self.root)


@unittest.skipUnless(DS.DEFAULT_V2.is_file(), 'нет досье второй версии')
class TestRealPromiseTable(unittest.TestCase):
    """Ревью 06.11: шаблоны проверять на настоящей таблице §19 и полным путём карточки, а не только на маленькой фикстуре."""

    def setUp(self):
        self.env = patch.dict(os.environ, FACTORY_DOSSIER=str(DS.DEFAULT_V2))
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def levels(self, hook):
        c = card(entry={'lines': {'hook': hook, 'cta': 'See why'}, 'dossier': ['A1', 'P1', 'L6', 'PR01'], 'geo': 'US'})
        return {(f['rule'], f['level']) for f in M.check_card(c) + M.lint_card(c)}

    def blocks(self, hook):
        return sorted({rule for rule, level in self.levels(hook) if level == 'block'})

    def test_forbidden_claims_block(self):
        for hook, rule in (('Save 40% today.', 'promise_PR10'), ('Cancel in two clicks.', 'promise_PR19'),
                           ('30-day money-back.', 'promise_PR09'), ('Get your money back, no questions asked.', 'promise_PR09')):
            self.assertIn(rule, self.blocks(hook), hook)

    def test_owner_ok_claims_only_warn(self):
        """Max 06.11.2026, документ на согласование: разрешённое его словом завод не блокирует, а предупреждает."""
        for hook, rule in (('We check monthly.', 'promise_PR03'), ('We re-check every 30 days.', 'promise_PR03'),
                           ('It is legal to sell your number.', 'promise_PR12'), ('No federal law stops it.', 'promise_PR12'),
                           ('100,000+ protected.', 'promise_PR07'), ('No card, no account.', 'promise_PR20'),
                           ('499 sites sell phone numbers.', 'promise_PR04'), ('Spam calls will stop.', 'promise_PR05')):
            self.assertNotIn(rule, self.blocks(hook), hook)
            self.assertIn((rule, 'warn'), self.levels(hook), hook)
        # линт карточки отдаёт только запреты: число сайтов и обещание про звонки больше не запрет (цифре по-прежнему нужен источник)
        self.assertFalse({'lint_site_count', 'lint_forbidden_words'} & set(self.blocks('499 sites sell phone numbers.')))
        self.assertFalse(self.blocks('Spam calls will stop.'))

    def test_honest_denials_pass(self):
        for hook in ('We never promise that calls will stop.', 'We do not offer credit monitoring.', '$29.99 today, then $49.99 every 3 months.'):
            self.assertFalse([r for r in self.blocks(hook) if r.startswith('promise_')], hook)

    def test_real_refs(self):
        refs = DS.refs()
        self.assertEqual(len(refs['A']), 24)
        self.assertEqual(refs['P'], {'P1', 'P2', 'P3', 'P4'})
        self.assertTrue({'SP', 'SC', 'LK'} <= refs['D'])
        self.assertTrue(5 <= len(refs['L']) <= 10)
        self.assertGreaterEqual(len(refs['PR']), 20)


if __name__ == '__main__':
    unittest.main()
