# -*- coding: utf-8 -*-
"""Тесты etalon fill: раскладка строк карточки смысла по слотам шаблона.
Запуск: python -m unittest tests.test_etalon_fill
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


import etalon as E  # noqa: E402
import meaning as M  # noqa: E402


# ---------------------------------------------------------------- helpers

ENTRY = {
    "d": "ID",
    "geo": "WW",
    "story": {
        "moment": "Someone tried to get into my bank account at 2 a.m.",
        "step": "PersProtect warned me about the reset.",
        "result": "I changed my password in time."
    },
    "lines": {
        "hook": "Someone tried my bank account at 2 a.m.",
        "subtext": "PersProtect warned me. I changed my password in time.",
        "cta": "See what leaked"
    },
    "scene": "x"
}

TEMPLATE_ALERT = (
    '<div>{{tag}}</div>'
    '<div>{{head}}</div>'
    '<div>{{sub}}</div>'
    '<div>{{cta}}</div>'
    '<div>{{brand}}</div>'
    '<img src="{{base}}">'
)


def _make_state(tmp):
    """Build a temporary state directory with sample etalon folders and a meaning card."""
    state = Path(tmp) / 'state'

    # fx_alert_t1 — target folder
    t1 = state / 'etalon' / 'fx_alert_t1'
    t1.mkdir(parents=True, exist_ok=True)
    (t1 / 'template.html').write_text(TEMPLATE_ALERT, encoding='utf-8')
    E._write_json(t1 / 'bases.json', {"ID": {"prompt": "p"}})

    # fx_alert_s1 — sibling with same slots and a copy.json
    s1 = state / 'etalon' / 'fx_alert_s1'
    s1.mkdir(parents=True, exist_ok=True)
    (s1 / 'template.html').write_text(TEMPLATE_ALERT, encoding='utf-8')
    E._write_json(s1 / 'copy.json', {
        "LK": {
            "tag": "Breach alert",
            "head": "The 'bank' called\nthe day my data leaked.",
            "sub": "PersProtect had warned me.",
            "cta": "Check my email",
            "base": "LK"
        },
        "_skip": {"SP": "x"}
    })

    # fx_other — different slots
    other = state / 'etalon' / 'fx_other'
    other.mkdir(parents=True, exist_ok=True)
    (other / 'template.html').write_text('<div>{{l1}}</div><div>{{l2}}</div>', encoding='utf-8')
    E._write_json(other / 'copy.json', {"X": {"l1": "a", "l2": "b"}})

    # meaning cards
    meaning_dir = Path(tmp) / 'meaning'
    presets = meaning_dir / 'presets'
    presets.mkdir(parents=True, exist_ok=True)
    E._write_json(presets / 'meaning_cards.json', {
        "cards": [
            {
                "id": "fx_card",
                "geo": "WW",
                "directions": [ENTRY]
            }
        ]
    })

    return state, meaning_dir


class TestTemplateSlots(unittest.TestCase):
    def test_slots(self):
        """template_slots → ['tag', 'head', 'sub', 'cta', 'brand'] (no base, order kept, no duplicates)."""
        with tempfile.TemporaryDirectory() as tmp:
            state, _ = _make_state(tmp)
            folder = E._folder(state, 'fx_alert_t1')
            slots = E.template_slots(folder)
            self.assertEqual(slots, ['tag', 'head', 'sub', 'cta', 'brand'])

    def test_no_template(self):
        """No template.html → []."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'nonexistent'
            self.assertEqual(E.template_slots(folder), [])

    def test_duplicates(self):
        """Duplicate slot names appear only once."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'dup'
            folder.mkdir(parents=True, exist_ok=True)
            (folder / 'template.html').write_text(
                '<div>{{x}}</div><div>{{y}}</div><div>{{x}}</div>',
                encoding='utf-8'
            )
            self.assertEqual(E.template_slots(folder), ['x', 'y'])


class TestFillExamples(unittest.TestCase):
    def test_one_example(self):
        """fill_examples → exactly one example (from fx_alert_s1, key LK; _skip ignored); fx_other not used."""
        with tempfile.TemporaryDirectory() as tmp:
            state, _ = _make_state(tmp)
            slots = ['tag', 'head', 'sub', 'cta', 'brand']
            examples = E.fill_examples(state, 'fx_alert_t1', slots)
            self.assertEqual(len(examples), 1)
            ex = examples[0]
            self.assertEqual(ex['tag'], 'Breach alert')
            self.assertEqual(ex['head'], "The 'bank' called\nthe day my data leaked.")
            self.assertNotIn('base', ex)  # brand is a slot, but base is not in slots; base is in template but excluded


class TestFillPrompt(unittest.TestCase):
    def test_contains_example(self):
        """fill_prompt contains the example JSON and key phrases."""
        with tempfile.TemporaryDirectory() as tmp:
            state, _ = _make_state(tmp)
            slots = ['tag', 'head', 'sub', 'cta', 'brand']
            examples = E.fill_examples(state, 'fx_alert_t1', slots)
            prompt = E.fill_prompt(slots, examples, ENTRY)
            self.assertIn('Breach alert', prompt)
            self.assertIn('Someone tried to get into my bank account', prompt)
            self.assertIn('Fill exactly these slots: tag, head, sub, cta, brand', prompt)
            self.assertIn('Leave the slots brand and source empty', prompt)

    def test_no_examples(self):
        """fill_prompt with no examples contains '(no earlier ads)'."""
        prompt = E.fill_prompt(['a'], [], ENTRY)
        self.assertIn('(no earlier ads)', prompt)

    def test_new_rule_lines(self):
        """fill_prompt contains the two new rule lines from v2."""
        prompt = E.fill_prompt(['tag', 'head', 'sub', 'cta', 'brand', 'm1', 'm2'], [], ENTRY)
        # The reply slot line
        self.assertIn('The reply slot (like m2) is what the person typed back to the sender', prompt)
        self.assertIn('never the ending of the story', prompt)
        # The harm-fit line
        self.assertIn('If the harm of the moment does not fit a short slot', prompt)
        self.assertIn('never drop the harm', prompt)


class TestFillCopy(unittest.TestCase):
    def _fake_run(self, prompt, images, **kw):
        """A fake run that returns a pre-defined answer."""
        self._called_with = dict(prompt=prompt, images=images, kw=kw)
        if getattr(self, '_first_call', None) is None:
            self._first_call = self._called_with  # первый вызов — сама раскладка; второй может быть повтором (09.11: длина слота)
        return {
            'json': {
                'slots': {
                    'tag': 'Security alert',
                    'head': 'Someone tried my\nbank account at 2 a.m.',
                    'sub': 'PersProtect warned me.\nI changed my password.',
                    'cta': 'See what leaked',
                    'brand': 'Norton'
                }
            },
            'cost': 0.001
        }

    @patch('dossier.promise_findings', return_value=[])
    def test_fill_copy_writes_row(self, mock_pf):
        """fill_copy writes copy.json['ID'], brand == '', base == 'ID', findings include copy_new_words."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            self._called_with = None
            self._first_call = None
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run
            )
            # Check the run call
            self.assertIsNotNone(self._called_with)
            self.assertEqual(self._called_with['images'], [])
            # первый вызов — раскладка; sub длиннее примера на 15 % вызывает повтор copy_slot_long (09.11)
            self.assertEqual(self._first_call['kw']['kind'], 'etalon_fill')
            self.assertEqual(self._called_with['kw']['ref_id'], 'fx_alert_t1')
            # Check row
            row = result['row']
            self.assertEqual(row['brand'], '')
            self.assertEqual(row['base'], 'ID')
            self.assertEqual(row['tag'], 'Security alert')
            self.assertIn('Someone tried my', row['head'])
            # Check copy.json written
            folder = E._folder(state, 'fx_alert_t1')
            copy_data = json.loads((folder / 'copy.json').read_text(encoding='utf-8'))
            self.assertIn('ID', copy_data)
            self.assertEqual(copy_data['ID']['brand'], '')
            self.assertEqual(copy_data['ID']['base'], 'ID')
            # подпись формата (tag «Security alert») не утверждение: новых слов нет; единственный пример шаблона короче —
            # срабатывает только длина слота (09.11), повтор вернул ту же раскладку и не взят
            self.assertEqual({f['rule'] for f in result['findings']}, {'copy_slot_long'})
            self.assertEqual(result['retry'], 'rejected')
            # cost: раскладка + повтор
            self.assertAlmostEqual(result['cost'], 0.002)
            self.assertEqual(result['examples'], 1)

    @patch('dossier.promise_findings', return_value=[])
    def test_dry_does_not_write(self, mock_pf):
        """dry=True → copy.json of fx_alert_t1 not created."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run, dry=True
            )
            folder = E._folder(state, 'fx_alert_t1')
            self.assertFalse((folder / 'copy.json').is_file(),
                             msg='copy.json should not be created when dry=True')

    @patch('dossier.promise_findings', return_value=[])
    def test_unknown_card(self, mock_pf):
        """Unknown card → ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            with self.assertRaises(ValueError) as ctx:
                E.fill_copy('fx_alert_t1', 'ID', 'no_such_card',
                            state=state, meaning_root=meaning_dir, run=self._fake_run)
            self.assertIn('Нет карточки смысла', str(ctx.exception))

    @patch('dossier.promise_findings', return_value=[])
    def test_card_without_direction(self, mock_pf):
        """Card without that direction → ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            with self.assertRaises(ValueError) as ctx:
                E.fill_copy('fx_alert_t1', 'SP', 'fx_card',
                            state=state, meaning_root=meaning_dir, run=self._fake_run)
            self.assertIn('не берёт направление', str(ctx.exception))

    def test_empty_json(self):
        """Fake run returning {'json': {}} → ValueError."""
        def bad_run(prompt, images, **kw):
            return {'json': {}}
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            with self.assertRaises(ValueError) as ctx:
                E.fill_copy('fx_alert_t1', 'ID', 'fx_card',
                            state=state, meaning_root=meaning_dir, run=bad_run)
            self.assertIn('Модель не вернула слоты', str(ctx.exception))

    @patch('dossier.promise_findings')
    def test_promise_findings_added(self, mock_pf):
        """promise_findings returns block → a finding with rule 'promise_geo_calls' and level 'warn'."""
        mock_pf.return_value = [
            {'level': 'block', 'rule': 'promise_geo_calls', 'text': 'stops calls', 'fix': 'PR11'}
        ]
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=self._fake_run
            )
            found = [f for f in result['findings'] if f['rule'] == 'promise_geo_calls']
            # заглушка отвечает block на любой текст: по одной находке на каждый непустой слот (tag, head, sub, cta)
            self.assertEqual(len(found), 4)
            self.assertTrue(all(f['level'] == 'warn' for f in found))
            self.assertIn('stops calls', found[0]['text'])
            self.assertIn('PR11', found[0]['text'])


class TestCopyFindings(unittest.TestCase):
    def test_harm_missing(self):
        """row without any harm word in big text → copy_harm_missing."""
        row = {'tag': 'Hi', 'head': 'Just a nice day', 'sub': 'Everything is fine', 'cta': 'Click'}
        entry = {'lines': {'hook': 'Fine day'}, 'story': {}}
        findings = E.copy_findings(row, entry)
        rules = [f['rule'] for f in findings]
        self.assertIn('copy_harm_missing', rules)

    def test_brand_missing(self):
        """row without PersProtect → copy_brand_missing."""
        row = {'tag': 'Hi', 'head': 'Someone took my money', 'sub': 'I was scared', 'cta': 'Click'}
        entry = {'lines': {'hook': 'Money taken'}, 'story': {'moment': 'Someone took my money'}}
        findings = E.copy_findings(row, entry)
        rules = [f['rule'] for f in findings]
        self.assertIn('copy_brand_missing', rules)

    def test_new_words(self):
        """row with 'guaranteed' → copy_new_words text contains 'guaranteed'."""
        row = {'tag': 'Hi', 'head': 'Guaranteed protection', 'sub': 'PersProtect blocked them', 'cta': 'Click'}
        entry = {'lines': {'hook': 'Protection'}, 'story': {'moment': 'Blocked'}}
        findings = E.copy_findings(row, entry)
        new_words = next((f for f in findings if f['rule'] == 'copy_new_words'), None)
        self.assertIsNotNone(new_words)
        self.assertIn('guaranteed', new_words['text'])

    def test_wordy(self):
        """20-word head → copy_wordy."""
        head = 'word ' * 20  # 20 words
        row = {'tag': 'Hi', 'head': head.strip(), 'sub': 'PersProtect helped.', 'cta': 'Go'}
        entry = {'lines': {'hook': 'word'}, 'story': {'moment': 'word'}}
        findings = E.copy_findings(row, entry)
        rules = [f['rule'] for f in findings]
        self.assertIn('copy_wordy', rules)

    def test_labels_not_counted(self):
        """Words only in tag/cta do not count for harm/brand/wordy (tag is a label slot)."""
        row = {'tag': 'harm', 'head': 'Nice day', 'sub': 'All good', 'cta': 'persprotect'}
        entry = {'lines': {'hook': 'Nice'}, 'story': {'moment': 'Day'}}
        findings = E.copy_findings(row, entry)
        rules = [f['rule'] for f in findings]
        self.assertIn('copy_harm_missing', rules)  # harm only in tag, not in big text
        self.assertIn('copy_brand_missing', rules)  # persprotect only in cta (label), not in big text
        # word count: head + sub = 4 words, not > 18
        self.assertNotIn('copy_wordy', rules)


class TestCmdFillParser(unittest.TestCase):
    def test_parser(self):
        """factory.py-free check — parse fill args."""
        import argparse
        p = argparse.ArgumentParser()
        sp = p.add_subparsers()
        E.register(sp)
        args = p.parse_args(['etalon', 'fill', 'x', '--direction', 'ID', '--meaning', 'c', '--dry'])
        self.assertEqual(args.fn, E.cmd_fill)
        self.assertTrue(args.dry)
        self.assertEqual(args.direction, 'ID')
        self.assertEqual(args.meaning, 'c')
        self.assertEqual(args.id, 'x')


# ----------------------------------------------------------------
# v2 tests: retry logic, new rule lines, FILL_MODEL constant
# ----------------------------------------------------------------

class TestFillModelConstant(unittest.TestCase):
    def test_fill_model(self):
        """FILL_MODEL == 'anthropic/claude-sonnet-5.5'."""
        self.assertEqual(E.FILL_MODEL, 'anthropic/claude-sonnet-5.5')


class TestFillWeight(unittest.TestCase):
    def test_weights(self):
        """_fill_weight: 5 for copy_harm_missing, 3 for copy_brand_missing, 1 for copy_wordy, sum."""
        findings = [
            {'rule': 'copy_harm_missing'},
            {'rule': 'copy_brand_missing'},
            {'rule': 'copy_wordy'},
            {'rule': 'copy_new_words'},  # not counted
        ]
        self.assertEqual(E._fill_weight(findings), 5 + 3 + 1)

    def test_empty(self):
        self.assertEqual(E._fill_weight([]), 0)


class TestFillCopyRetry(unittest.TestCase):
    """Retry logic tests using a counter-based fake run."""

    def _make_retry_run(self, answers):
        """Return a callable that returns successive answers from `answers` list.
        Each answer is a dict with 'json' -> {'slots' -> ...} or a 'cost'.
        """
        class _Run:
            def __init__(self, answers):
                self.answers = answers
                self.call_count = 0
                self.calls = []

            def __call__(self, prompt, images, **kw):
                idx = self.call_count
                self.call_count += 1
                self.calls.append({'prompt': prompt, 'images': images, 'kw': dict(kw)})
                if idx < len(self.answers):
                    return self.answers[idx]
                return {'json': {'slots': {}}, 'cost': 0.001}

        return _Run(answers)

    @patch('dossier.promise_findings', return_value=[])
    def test_retry_kept(self, mock_pf):
        """First row has no harm (head 'My email sat in a leak'), second row has harm
        (head 'Someone tried my bank account') → retry 'kept', 2 calls,
        second call kind == 'etalon_fill_retry', prompt contains 'Your previous placement' and 'copy_harm_missing'."""
        # First answer: no harm, brand missing (no PersProtect), no wordy issue
        answer1 = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'My email sat in a leak',
                    'sub': 'I never knew.',
                    'cta': 'Check',
                    'brand': ''
                }
            },
            'cost': 0.001
        }
        # Second answer: has harm and brand
        answer2 = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'Someone tried my bank account',
                    'sub': 'PersProtect warned me.',
                    'cta': 'Check',
                    'brand': ''
                }
            },
            'cost': 0.002
        }
        run = self._make_retry_run([answer1, answer2])
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=run
            )
            # Verify retry
            self.assertEqual(result['retry'], 'kept')
            self.assertEqual(run.call_count, 2)
            # Check the retry call details
            retry_call = run.calls[1]
            self.assertEqual(retry_call['kw']['kind'], 'etalon_fill_retry')
            self.assertIn('Your previous placement', retry_call['prompt'])
            self.assertIn('copy_harm_missing', retry_call['prompt'])
            # The written row should be the second (with harm)
            self.assertIn('Someone tried my bank account', result['row']['head'])
            self.assertIn('PersProtect', result['row']['sub'])

    @patch('dossier.promise_findings', return_value=[])
    def test_retry_rejected(self, mock_pf):
        """Second row is also without harm and longer → first row kept, retry 'rejected'."""
        # First answer: no harm ('leak' not in HARM_RE), no PersProtect (short)
        answer1 = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'Data leak',
                    'sub': 'Oh no.',
                    'cta': 'Check',
                    'brand': ''
                }
            },
            'cost': 0.001
        }
        # Second answer: also no harm, and longer (more words → wordy too, but still no harm or brand)
        # 'just' 'nice' 'day' 'fine' etc do NOT match HARM_RE
        answer2 = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'Just a nice day everything is fine and wonderful and great and lovely',
                    'sub': 'Oh no it was just a terrible thing here today',
                    'cta': 'Check',
                    'brand': ''
                }
            },
            'cost': 0.002
        }
        run = self._make_retry_run([answer1, answer2])
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=run
            )
            self.assertEqual(result['retry'], 'rejected')
            # First row kept (short head)
            self.assertEqual(result['row']['head'], 'Data leak')
            self.assertEqual(run.call_count, 2)

    @patch('dossier.promise_findings', return_value=[])
    def test_no_retry(self, mock_pf):
        """First row has no copy_harm_missing, copy_brand_missing, or copy_wordy → no retry."""
        answer = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'Someone tried my account',
                    'sub': 'PersProtect warned me.',
                    'cta': 'Check now',
                    'brand': ''
                }
            },
            'cost': 0.001
        }
        run = self._make_retry_run([answer])
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=run
            )
            self.assertEqual(result['retry'], 'none')
            self.assertEqual(run.call_count, 1)

    @patch('dossier.promise_findings', return_value=[])
    def test_retry_empty_second(self, mock_pf):
        """Second call returns empty dict (no slots) → retry 'rejected', first row kept."""
        answer1 = {
            'json': {
                'slots': {
                    'tag': 'Alert',
                    'head': 'My email sat in a leak',
                    'sub': 'I never knew.',
                    'cta': 'Check',
                    'brand': ''
                }
            },
            'cost': 0.001
        }
        answer2 = {'json': {}, 'cost': 0.001}
        run = self._make_retry_run([answer1, answer2])
        with tempfile.TemporaryDirectory() as tmp:
            state, meaning_dir = _make_state(tmp)
            result = E.fill_copy(
                'fx_alert_t1', 'ID', 'fx_card',
                state=state, meaning_root=meaning_dir,
                run=run
            )
            self.assertEqual(result['retry'], 'rejected')
            self.assertEqual(run.call_count, 2)
            # First row kept
            self.assertIn('My email', result['row']['head'])


if __name__ == '__main__':
    unittest.main()

class TestReplyContradiction(unittest.TestCase):
    """Человек ответил в переписке, а крупный текст говорит «не отвечал» — рецидив B5 (3 из 10) и B7."""

    ENTRY = {'d': 'SC', 'lines': {'hook': 'A scam text used my full name.', 'subtext': 'PersProtect showed which leaks had my email.'},
             'story': {'moment': 'A scam text used my full name.', 'step': 'PersProtect showed the leaks.', 'result': "I didn't answer."}}

    def test_contradiction_found(self):
        row = {'m1': 'Margaret, pay your fee.', 'm2': 'Who are you?', 'hook': 'A SCAM TEXT USED MY FULL NAME.',
               'sub': "PERSPROTECT SHOWED WHICH LEAKS HAD MY EMAIL. I DIDN'T ANSWER."}
        rules = [f['rule'] for f in E.copy_findings(row, self.ENTRY)]
        self.assertIn('copy_reply_contradiction', rules)

    def test_no_reply_no_contradiction(self):
        row = {'hook': 'A scam text used my full name.', 'sub': "PersProtect showed which leaks had my email. I didn't answer."}
        rules = [f['rule'] for f in E.copy_findings(row, self.ENTRY)]
        self.assertNotIn('copy_reply_contradiction', rules)

    def test_reply_without_denial(self):
        row = {'m1': 'Margaret, pay your fee.', 'm2': 'Who are you?', 'hook': 'A SCAM TEXT USED MY FULL NAME.',
               'sub': 'PERSPROTECT SHOWED WHICH LEAKS HAD MY EMAIL.'}
        rules = [f['rule'] for f in E.copy_findings(row, self.ENTRY)]
        self.assertNotIn('copy_reply_contradiction', rules)

    def test_weight_triggers_retry(self):
        self.assertEqual(E._fill_weight([{'rule': 'copy_reply_contradiction'}]), 5)


class TestSlotLong(unittest.TestCase):
    """Слот длиннее любого прежнего заполнения шаблона — не влезет в плашку (B7 09.11)."""

    def test_long_slot_found(self):
        ex = [{'sub': 'PERSPROTECT SHOWED ME.'}, {'sub': "MY DETAILS LEAKED. I DIDN'T REPLY."}]
        got = E.slot_long_findings({'sub': 'PERSPROTECT SHOWED ME WHICH LEAKS HAD MY EMAIL AND WHAT THEY HELD.'}, ex)
        self.assertEqual([f['rule'] for f in got], ['copy_slot_long'])

    def test_short_slot_ok_and_unknown_slot_skipped(self):
        ex = [{'sub': "MY DETAILS LEAKED. I DIDN'T REPLY."}]
        self.assertEqual(E.slot_long_findings({'sub': 'PERSPROTECT SHOWED ME.', 'hook': 'x' * 200}, ex), [])

    def test_weight(self):
        self.assertEqual(E._fill_weight([{'rule': 'copy_slot_long'}]), 3)
