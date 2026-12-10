# -*- coding: utf-8 -*-
"""Тесты смысла образца до отрисовки (BRIEF meaning): карточки, проверки,
одобрение, ответы, кейсы, решения, черновик промпта, сохранение.

Своя фикстура во временной папке: маленькие пресеты тест создаёт сам, живые
пресеты не меняются. Один тест читает живые пресеты только на чтение.

Запуск: python -m unittest tests.test_meaning
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'factory'))

import meaning  # noqa: E402
import dossier as _dossier  # noqa: E402

# Эти тесты проверяют правила карточки, написанные до досье второй версии; правила досье v2 (ссылки, таблица обещаний,
# проверка перед генерацией) проверяет tests/test_dossier_gate.py на своей фикстуре. Здесь досье закреплено первой версией.
_ENV = None


def setUpModule():
    global _ENV
    from unittest.mock import patch
    import os
    if _dossier.DEFAULT_V1.is_file():
        _ENV = patch.dict(os.environ, FACTORY_DOSSIER=str(_dossier.DEFAULT_V1))
        _ENV.start()


def tearDownModule():
    if _ENV is not None:
        _ENV.stop()


# ---------------------------------------------------------------- фикстура

def direction(d, head=None, sub=None, cta=None, **over):
    """Одна запись направления, все поля заполнены."""
    entry = {
        'd': d,
        'hook_type': 'question-provocation',
        'motivation': 'curiosity',
        'why_fits': 'ложится ' + d,
        'offer_because': 'захочет ' + d,
        'scene': 'сцена ' + d,
        'quiz': '/q-' + d,
        'first_screen': 'экран ' + d,
        'lines': {'head': head if head is not None else 'H ' + d,
                  'sub': sub if sub is not None else 'S ' + d,
                  'cta': cta if cta is not None else 'C ' + d},
    }
    entry.update(over)
    return entry


def base_card(**over):
    """Чистая карточка: ни одно правило check_card не срабатывает."""
    card = {
        'id': 'c1', 'num': 1, 'status': 'draft', 'title': 'Тест',
        'mode': 'A', 'ref_market': 'other',
        'ref_image': 'img/t.jpg',
        'ref_text': 'DOES IT WORK? · Learn more',
        'why_text': 'Вопрос, который человек уже задаёт.',
        'how_it_works': 'Реклама произносит его вопрос и обещает ответ.',
        'why_picture': 'Огромные буквы вместо картинки.',
        'offer': 'Понятный ответ после клика.',
        'must_keep': ['Настоящий вопрос'],
        'ours': 'Наш вопрос про звонки Medicare.',
        'evidence': [{'claim': 'Reps won\'t call out of the blue',
                      'source': 'FTC, 2025', 'url': 'https://x'}],
        'directions': [direction('SP')],
        'not_taken': [{'d': d, 'why': 'другая боль'} for d in ('SC', 'LK', 'DB', 'FS', 'ID')],
        'old': {}, 'question': '',
    }
    card.update(over)
    return card


def write_fixture(root):
    """Маленькие пресеты во временной папке + реальный шаблон meaning_read.md."""
    presets = Path(root) / 'presets'
    presets.mkdir(parents=True, exist_ok=True)

    (presets / 'meaning_cards.json').write_text(json.dumps({
        'schema': 'persprotect.meaning-cards/v1',
        'note': 'тестовые карточки',
        'cards': [base_card()],
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    (presets / 'meaning_cases.json').write_text(json.dumps({
        'schema': 'persprotect.meaning-cases/v1',
        'note': 'тестовые кейсы',
        'cases': [{
            'id': 'good_1', 'verdict': 'good', 'who': 'Никита', 'lines': 'стр. 26',
            'ref': {'image': 'img/r.jpg', 'text': 'Me, looking at competitors'},
            'ours': {'image': '', 'text': ''}, 'quote': 'он существует не просто так',
            'why': 'Картинка и есть конец шутки.', 'defects': [], 'fix': '',
        }],
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    (presets / 'meaning_defects.json').write_text(json.dumps({
        'schema': 'persprotect.meaning-defects/v1',
        'note': 'тестовые дефекты',
        'defects': {
            'cover_only': {
                'ru': 'Взяли только обложку',
                'how_to_see': 'Текст можно заменить любой фразой из банка.',
                'how_to_fix': 'Вернуться к вопросу «почему у них такой текст».',
            },
            'overload': {
                'ru': 'Перегруз',
                'how_to_see': 'Больше мыслей, чем у образца.',
                'how_to_fix': 'Оставить одну мысль.',
            },
        },
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    (presets / 'meaning_decisions.json').write_text(json.dumps({
        'schema': 'persprotect.meaning-decisions/v1',
        'note': 'тестовые решения',
        'decisions': [
            {'id': 'D1', 'date': '2026-11-05', 'question': 'q1', 'answer': 'a1',
             'rule': 'Глубокая работа по десяти концептам.'},
            {'id': 'D2', 'date': '2026-11-05', 'question': 'q2', 'answer': 'a2',
             'rule': 'Цифры только с источником.'},
        ],
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    (presets / 'meaning_read.md').write_text(
        'Разбери смысл образца.\n{{TRUTH}}\n{{FIRST_SCREENS}}\n'
        '{{DECISIONS}}\n{{DEFECTS}}\n{{CASES}}\nТекст образца: {{REF_TEXT}}\n',
        encoding='utf-8')

    (presets / 'product_truth.json').write_text(json.dumps({
        'what_it_is': 'Подписка, которая убирает данные из брокеров.',
        'free_step': 'Короткий квиз и бесплатная проверка почты.',
        'paid_step': 'Удаление и проверка каждые 30 дней.',
        'audience': 'Взрослые США, чаще 60+.',
        'not_true': ['Не гарантирует, что все звонки кончатся.'],
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    (presets / 'product_language.json').write_text(json.dumps({
        'first_screen': {
            'SP': {'question': 'Что вас сюда привело?', 'answer': 'Звонки не кончаются'},
            'SC': {'question': 'Что вас сюда привело?', 'answer': 'Чуть не попался'},
            'LK': {'question': 'Что вас сюда привело?', 'answer': 'Пришло уведомление'},
            'DB': {'question': 'Что вас сюда привело?', 'answer': 'Хочу убрать адрес'},
            'FS': {'question': 'Что приходит в сообщениях?', 'answer': 'Уведомление о доставке'},
            'ID': {'question': 'Что вас сюда привело?', 'answer': ''},
        },
    }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return Path(root)


class MeaningFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = write_fixture(self._tmp.name)
        self.data = meaning.load(self.root)


def rules_of(card):
    return {f['rule'] for f in meaning.check_card(card)}


# ---------------------------------------------------------------- строки

class LinesTextTest(unittest.TestCase):
    def test_joins_strings_and_list_items_and_skips_source(self):
        lines = {'head': 'One', 'rows': ['Two', 'Three'], 'source': 'Pew, 2025',
                 'cta': ''}
        self.assertEqual(meaning.lines_text(lines), 'One Two Three')

    def test_non_dict_is_empty(self):
        self.assertEqual(meaning.lines_text(None), '')
        self.assertEqual(meaning.lines_text([]), '')


# ---------------------------------------------------------------- правила check_card

class CheckCardTest(unittest.TestCase):
    def test_thinking_empty(self):
        bad = base_card(why_text='   ')
        self.assertIn('thinking_empty', rules_of(bad))
        bad = base_card(must_keep=[])
        self.assertIn('thinking_empty', rules_of(bad))
        self.assertNotIn('thinking_empty', rules_of(base_card()))

    def test_too_many_directions_and_rev_not_new_direction(self):
        four = base_card(directions=[direction('SP'), direction('SC'),
                                     direction('LK'), direction('DB')])
        self.assertIn('too_many_directions', rules_of(four))
        # rev не считается новым направлением: SP дважды, всего 3 направления
        revs = base_card(directions=[
            direction('SP', rev='a'), direction('SP', rev='b'),
            direction('SC'), direction('LK')])
        self.assertNotIn('too_many_directions', rules_of(revs))
        self.assertNotIn('too_many_directions', rules_of(base_card()))

    def test_no_refusal_reason(self):
        no_lk = base_card(not_taken=[{'d': d, 'why': 'другое'}
                                     for d in ('SC', 'DB', 'FS', 'ID')])
        self.assertIn('no_refusal_reason', rules_of(no_lk))
        self.assertNotIn('no_refusal_reason', rules_of(base_card()))

    def test_direction_empty(self):
        missing = base_card(directions=[direction('SP', first_screen='  ')])
        self.assertIn('direction_empty', rules_of(missing))
        no_lines = base_card(directions=[direction('SP', lines={})])
        self.assertIn('direction_empty', rules_of(no_lines))
        self.assertNotIn('direction_empty', rules_of(base_card()))

    def test_number_no_source(self):
        digit = base_card(directions=[direction('SP', lines={'head': '1 in 5 men',
                                                             'sub': 'x', 'cta': 'y'})],
                          evidence=[])
        self.assertIn('number_no_source', rules_of(digit))
        words = base_card(directions=[direction('SP', lines={'head': 'ONe in FIVE men',
                                                             'sub': 'x', 'cta': 'y'})],
                          evidence=[])
        self.assertIn('number_no_source', rules_of(words))
        half = base_card(directions=[direction('SP', lines={'head': 'More than half',
                                                            'sub': 'x', 'cta': 'y'})],
                         evidence=[])
        self.assertIn('number_no_source', rules_of(half))
        # источник есть, но не привязан к этому креативу: любой источник в карточке раньше снимал запрет на любую цифру
        loose = base_card(directions=[direction('SP', lines={'head': '1 in 5 men', 'sub': 'x', 'cta': 'y'})],
                          evidence=[{'claim': 'x', 'source': 'Pew, 2025'}])
        self.assertIn('number_no_source', rules_of(loose))
        other = base_card(directions=[direction('SP', lines={'head': '1 in 5 men', 'sub': 'x', 'cta': 'y'})],
                          evidence=[{'claim': 'x', 'source': 'Pew, 2025', 'source_for': ['SC']}])
        self.assertIn('number_no_source', rules_of(other))
        # тот же текст, источник назван для этого направления — не срабатывает
        with_source = base_card(directions=[direction('SP', lines={'head': '1 in 5 men',
                                                                   'sub': 'x', 'cta': 'y'})],
                                evidence=[{'claim': 'x', 'source': 'Pew, 2025', 'source_for': ['SP']}])
        self.assertNotIn('number_no_source', rules_of(with_source))
        by_rev = base_card(directions=[direction('SP', rev='a', lines={'head': '1 in 5 men', 'sub': 'x', 'cta': 'y'})],
                           evidence=[{'claim': 'x', 'source': 'Pew, 2025', 'source_for': ['SP.a']}])
        self.assertNotIn('number_no_source', rules_of(by_rev))
        self.assertNotIn('number_no_source', rules_of(base_card()))

    def test_glued_offer(self):
        glued = base_card(directions=[direction('SP', cta='Start with a free email check')])
        self.assertIn('glued_offer', rules_of(glued))
        glued2 = base_card(directions=[direction('SP', sub='We Go After The Lists')])
        self.assertIn('glued_offer', rules_of(glued2))
        self.assertNotIn('glued_offer', rules_of(base_card()))

    def test_same_line(self):
        same = base_card(directions=[direction('SP', head='Stop calls'),
                                     direction('SC', head='Stop calls')])
        self.assertIn('same_line', rules_of(same))
        same_sub = base_card(directions=[direction('SP', sub='Lists stay'),
                                         direction('LK', sub='Lists stay')])
        self.assertIn('same_line', rules_of(same_sub))
        # одинаковая строка у одного направления с разными rev — не срабатывает
        revs = base_card(directions=[direction('SP', head='Stop calls', rev='a'),
                                     direction('SP', head='Stop calls', rev='b')])
        self.assertNotIn('same_line', rules_of(revs))
        self.assertNotIn('same_line', rules_of(base_card()))

    def test_dead_core_warn(self):
        core = base_card(ref_text='1 in 5 men · Learn more',
                         directions=[direction('SP', lines={'head': 'Many people',
                                                            'sub': 'x', 'cta': 'y'})])
        self.assertIn('dead_core', rules_of(core))
        self.assertEqual([f['level'] for f in meaning.check_card(core)
                          if f['rule'] == 'dead_core'], ['warn'])
        kept = base_card(ref_text='1 in 5 men · Learn more',
                         directions=[direction('SP', lines={'head': '1 in 5 people',
                                                            'sub': 'x', 'cta': 'y'})])
        self.assertNotIn('dead_core', rules_of(kept))
        self.assertNotIn('dead_core', rules_of(base_card()))

    def test_overload_warn_and_ignored_keys(self):
        two_blocks = base_card(ref_text='A · B',
                               directions=[direction('SP', lines={'head': 'h', 'sub': 's',
                                                                  'cta': 'c', 'big': 'b'})])
        self.assertIn('overload', rules_of(two_blocks))
        self.assertEqual([f['level'] for f in meaning.check_card(two_blocks)
                          if f['rule'] == 'overload'], ['warn'])
        # служебные ключи не считаются
        many_ignored = base_card(ref_text='A · B',
                                 directions=[direction('SP', lines={'head': 'h', 'sub': 's',
                                                                    'cta': 'c', 'tag': 'x',
                                                                    'badge': 'x', 'source': 'x',
                                                                    'screen': 'x', 'search': 'x',
                                                                    'rows': ['x'], 'figures': 3,
                                                                    'marked': 1})])
        self.assertNotIn('overload', rules_of(many_ignored))
        self.assertNotIn('overload', rules_of(base_card()))


class CheckAllTest(unittest.TestCase):
    def test_same_cta_fires_after_three(self):
        cards = [
            base_card(id='c%d' % i, directions=[direction('SP', cta='Check my email free')])
            for i in range(1, 5)
        ]
        data = {'cards': cards}
        rules = [f['rule'] for f in meaning.check_all(data)]
        self.assertEqual(rules.count('same_cta'), 1)
        warn = [f for f in meaning.check_all(data) if f['rule'] == 'same_cta'][0]
        self.assertEqual(warn['level'], 'warn')

    def test_same_cta_three_is_fine(self):
        cards = [
            base_card(id='c%d' % i, directions=[direction('SP', cta='Check my email free')])
            for i in range(1, 4)
        ]
        data = {'cards': cards}
        self.assertNotIn('same_cta', [f['rule'] for f in meaning.check_all(data)])

    def test_where_gets_card_id(self):
        bad = base_card(why_text='')
        findings = meaning.check_all({'cards': [bad]})
        self.assertTrue(all(f['where'].startswith('c1.') for f in findings))
        self.assertTrue(any(f['rule'] == 'thinking_empty' for f in findings))

    def test_same_cta_is_case_insensitive(self):
        cards = [
            base_card(id='c%d' % i, directions=[direction('SP', cta='Check My EMAIL free')])
            for i in range(1, 5)
        ]
        rules = [f['rule'] for f in meaning.check_all({'cards': cards})]
        self.assertIn('same_cta', rules)


# ---------------------------------------------------------------- вопросы

class OpenQuestionsTest(MeaningFixture):
    def test_questions_for_empty_places_and_unanswered_question(self):
        card = base_card(why_text='',
                         directions=[direction('SP', quiz='')],
                         question='Что нарисовать в телефоне?')
        questions = meaning.open_questions(card)
        self.assertIn('Почему у них такой текст?', questions)
        self.assertIn('SP: Куда ведёт клик?', questions)
        self.assertIn('Что нарисовать в телефоне?', questions)

    def test_question_answered_is_not_asked(self):
        card = base_card(question='Вопрос человека.')
        card['answers'] = {'q': {'verdict': 'ok', 'note': 'ответ Max'}}
        self.assertNotIn('Вопрос человека.', meaning.open_questions(card))
        # ответ без заметки — вопрос остаётся
        card['answers'] = {'q': {'verdict': 'ok', 'note': ' '}}
        self.assertIn('Вопрос человека.', meaning.open_questions(card))


# ---------------------------------------------------------------- одобрение

class ApproveTest(unittest.TestCase):
    def test_approve_refuses_on_block(self):
        data = {'cards': [base_card(why_text='')]}
        with self.assertRaises(ValueError) as ctx:
            meaning.approve(data, 'c1', 'max', 'слова Max')
        self.assertIn('thinking_empty', str(ctx.exception))

    def test_approve_empty_and_unknown(self):
        data = {'cards': [base_card()]}
        with self.assertRaises(ValueError):
            meaning.approve(data, 'c1', '', 'evidence')
        with self.assertRaises(ValueError):
            meaning.approve(data, 'c1', 'max', '   ')
        with self.assertRaises(ValueError):
            meaning.approve(data, 'nope', 'max', 'evidence')

    def test_approve_ok_sets_approved(self):
        data = {'cards': [base_card()]}
        card = meaning.approve(data, 'c1', 'max', 'слова Max', today='2026-11-06')
        self.assertEqual(card['status'], 'approved')
        self.assertEqual(card['approved']['by'], 'max')
        self.assertEqual(card['approved']['date'], '2026-11-06')
        self.assertEqual(card['approved']['sha'], meaning.content_sha(card))
        self.assertTrue(meaning.is_approved(card))

    def test_is_approved_drops_after_edit_and_answers_do_not_matter(self):
        data = {'cards': [base_card()]}
        card = meaning.approve(data, 'c1', 'max', 'слова Max')
        self.assertTrue(meaning.is_approved(card))
        card['answers'] = {'q': {'verdict': 'ok', 'note': 'заметка'}}
        self.assertTrue(meaning.is_approved(card), 'ответы не входят в sha')
        card['title'] = 'Правка после одобрения'
        self.assertFalse(meaning.is_approved(card))


# ---------------------------------------------------------------- ответы

class SetAnswersTest(MeaningFixture):
    def test_four_doc_id_formats_and_unknown(self):
        answers = {
            'c1__read': {'verdict': 'ok', 'note': 'прочитано'},
            'c1__q': {'verdict': 'answered', 'note': 'ответ на вопрос'},
            'c1__SP': {'verdict': 'ok', 'note': 'направление ок'},
            'c1__SP__a': {'verdict': 'ok', 'note': 'ревизия a'},
            'c1__SC__b': {'verdict': 'no', 'note': 'не подходит'},
            'nope__read': {'verdict': 'ok', 'note': 'нет карточки'},
            'no_sep': {'verdict': 'ok', 'note': 'нет двойного подчёркивания'},
        }
        result = meaning.set_answers(self.data, answers)
        self.assertEqual(result['saved'], 5)
        self.assertEqual(sorted(result['unknown']), ['no_sep', 'nope__read'])
        card = self.data['cards'][0]
        self.assertEqual(card['answers']['read']['verdict'], 'ok')
        self.assertEqual(card['answers']['q']['note'], 'ответ на вопрос')
        # ключ — часть после первого __; rev остаётся в ключе (SP__a)
        self.assertEqual(card['answers']['SP'], {'verdict': 'ok', 'note': 'направление ок'})
        self.assertEqual(card['answers']['SP__a'], {'verdict': 'ok', 'note': 'ревизия a'})
        self.assertEqual(card['answers']['SC__b']['verdict'], 'no')


# ---------------------------------------------------------------- кейсы и решения

class AddCaseTest(MeaningFixture):
    def test_unknown_defect_error(self):
        with self.assertRaises(ValueError):
            meaning.add_case(self.data, case_id='x1', verdict='bad', who='Никита',
                             lines='стр. 10', ref_image='i.jpg', ref_text='R',
                             why='почему', defects=['not_a_defect'])

    def test_duplicate_and_bad_verdict(self):
        meaning.add_case(self.data, case_id='x1', verdict='bad', who='Никита',
                         lines='стр. 10', ref_image='', ref_text='R',
                         why='почему', defects=[])
        with self.assertRaises(ValueError):
            meaning.add_case(self.data, case_id='x1', verdict='good', who='Никита',
                             lines='стр. 10', ref_image='', ref_text='R',
                             why='почему', defects=[])
        with self.assertRaises(ValueError):
            meaning.add_case(self.data, case_id='x2', verdict='nope', who='Никита',
                             lines='стр. 10', ref_image='', ref_text='R',
                             why='почему', defects=[])

    def test_add_case_shape_like_preset(self):
        case = meaning.add_case(self.data, case_id='x3', verdict='bad', who='Никита',
                                lines='стр. 18', ref_image='img/r.jpg', ref_text='Now Trending',
                                why='Новость пропала', defects=['cover_only'],
                                fix='Найти наш вопрос месяца', quote='ты взял обложку',
                                ours_image='img/o.jpg', ours_text='Spam calls')
        self.assertEqual(case['ref'], {'image': 'img/r.jpg', 'text': 'Now Trending'})
        self.assertEqual(case['ours'], {'image': 'img/o.jpg', 'text': 'Spam calls'})
        self.assertEqual(case['defects'], ['cover_only'])
        self.assertEqual(self.data['cases'][-1]['id'], 'x3')


class AddDecisionTest(MeaningFixture):
    def test_next_number(self):
        decision = meaning.add_decision(self.data, 'Вопрос?', 'Ответ.', 'Правило.',
                                        today='2026-11-06')
        self.assertEqual(decision['id'], 'D3')
        self.assertEqual(decision['date'], '2026-11-06')
        self.assertEqual(self.data['decisions'][-1]['id'], 'D3')
        decision = meaning.add_decision(self.data, 'Ещё?', 'Да.', 'Ещё правило.')
        self.assertEqual(decision['id'], 'D4')

    def test_empty_field_error(self):
        with self.assertRaises(ValueError):
            meaning.add_decision(self.data, '', 'Ответ.', 'Правило.')
        with self.assertRaises(ValueError):
            meaning.add_decision(self.data, 'Вопрос?', '  ', 'Правило.')
        with self.assertRaises(ValueError):
            meaning.add_decision(self.data, 'Вопрос?', 'Ответ.', '')


# ---------------------------------------------------------------- новая карточка

class NewCardTest(MeaningFixture):
    def test_bad_id(self):
        for bad in ('Bad Id', 'a-b', '', 'id with space', 'АЯ'):
            with self.assertRaises(ValueError):
                meaning.new_card(self.data, bad, 'img.jpg', 'text')

    def test_valid_id_with_digits_and_underscore(self):
        card = meaning.new_card(self.data, '1a_b_2', 'img.jpg', 'text')
        self.assertEqual(card['id'], '1a_b_2')

    def test_duplicate_id(self):
        with self.assertRaises(ValueError):
            meaning.new_card(self.data, 'c1', 'img.jpg', 'text')

    def test_new_card_defaults(self):
        card = meaning.new_card(self.data, 'c2', 'img.jpg', 'Text of sample', title='Название')
        self.assertEqual(card['id'], 'c2')
        self.assertEqual(card['num'], 2)
        self.assertEqual(card['status'], 'draft')
        self.assertEqual(card['ref_image'], 'img.jpg')
        self.assertEqual(card['ref_text'], 'Text of sample')
        self.assertEqual(card['title'], 'Название')
        for key in ('why_text', 'how_it_works', 'why_picture', 'offer', 'ours', 'question'):
            self.assertEqual(card[key], '')
        for key in ('must_keep', 'evidence', 'directions', 'not_taken'):
            self.assertEqual(card[key], [])
        self.assertEqual(card['old'], {})


# ---------------------------------------------------------------- сохранение

class SaveTest(MeaningFixture):
    def test_save_keeps_schema_and_note_and_rewrites_only_changed(self):
        cases_before = (self.root / 'presets' / 'meaning_cases.json').read_bytes()
        cards_file = self.root / 'presets' / 'meaning_cards.json'
        card = meaning.new_card(self.data, 'c9', 'img.jpg', 'text')
        self.data['cards'].append(card)
        meaning.save(self.data, self.root)

        reloaded = json.loads(cards_file.read_text(encoding='utf-8'))
        self.assertEqual(reloaded['schema'], 'persprotect.meaning-cards/v1')
        self.assertIn('тестовые карточки', reloaded['note'])
        self.assertEqual(len(reloaded['cards']), 2)

        # не изменившийся файл не переписывается
        cases_after = (self.root / 'presets' / 'meaning_cases.json').read_bytes()
        self.assertEqual(cases_before, cases_after)
        self.assertFalse(list((self.root / 'presets').glob('*.tmp')))

    def test_save_without_changes_writes_nothing(self):
        cards_before = (self.root / 'presets' / 'meaning_cards.json').read_bytes()
        meaning.save(self.data, self.root)
        self.assertEqual((self.root / 'presets' / 'meaning_cards.json').read_bytes(),
                         cards_before)


# ---------------------------------------------------------------- черновик промпта

class DraftPromptTest(MeaningFixture):
    def test_draft_prompt_has_all_parts_and_no_placeholders(self):
        cases = self.data['cases']
        cases.append({
            'id': 'bad_1', 'verdict': 'bad', 'who': 'Никита', 'lines': 'стр. 28',
            'ref': {'image': '', 'text': 'Me, cat'},
            'ours': {'image': '', 'text': 'Two product lines'},
            'quote': '', 'why': 'Одна шутка и две фразы про продукт.',
            'defects': ['overload'], 'fix': 'Оставить одну строку.',
        })
        text = meaning.draft_prompt(self.data, 'SAMPLE TEXT 42', root=self.root)
        self.assertIn('SAMPLE TEXT 42', text)
        self.assertIn('Взяли только обложку', text)
        self.assertIn('Глубокая работа по десяти концептам.', text)
        self.assertIn('Подписка, которая убирает данные из брокеров.', text)
        self.assertIn('Звонки не кончаются', text)
        self.assertIn('Me, cat', text)
        self.assertNotIn('{{', text)


# ---------------------------------------------------------------- живые пресеты (чтение)

class LivePresetsTest(unittest.TestCase):
    def test_live_cards_have_no_blocks(self):
        # решение Max D10: покрытие широкое, если у каждого направления своя причина
        data = meaning.load()
        self.assertGreaterEqual(len(data['cards']), 10)  # новые карточки-черновики не ломают тест
        for card in data['cards']:
            blocks = [f['rule'] for f in meaning.check_card(card) + meaning.lint_card(card) if f['level'] == 'block']
            self.assertEqual(blocks, [], card.get('id'))
        self.assertIn('defects', data)
        self.assertTrue(data['defects'])
        self.assertGreaterEqual(len(data['decisions']), 1)


if __name__ == '__main__':
    unittest.main()

class GateTest(unittest.TestCase):
    """Гейты решений Max 05.11.2026: цифра и Medicare с источником, образец нельзя размножить без разбора."""

    def setUp(self):
        import lint
        self.lint = lint
        self.guards = json.loads((Path(meaning.ROOT) / 'presets' / 'guardrails.json').read_text(encoding='utf-8'))

    def rules(self, hook, meta=None):
        return {x['rule'] for x in self.lint.lint_item({'hook': hook, 'sub': '', 'cta': ''}, meta, self.guards) if x['level'] == 'block'}

    def test_number_needs_source_in_card(self):
        text = '1 in 5 Americans get a scam text every day'
        self.assertIn('number_source', self.rules(text))
        self.assertNotIn('number_source', self.rules(text, {'source_checked': True}))

    def test_source_does_not_lift_medicare(self):
        # источник есть у всех карточек: раньше это отключало запрет целиком
        text = 'DOES MEDICARE CALL YOU?'
        self.assertIn('medicare', self.rules(text))
        self.assertIn('medicare', self.rules(text, {'source_checked': True}))
        self.assertIn('medicare', self.rules('IS THAT "MEDICARE" CALL REAL?', {'source_checked': True}))
        self.assertNotIn('medicare', self.rules('IS THAT "MEDICARE" CALL FAKE?'))
        self.assertNotIn('medicare', self.rules('Fake "Medicare" Caller'))

    def test_setting_name_is_not_a_promise(self):
        found = lambda hook: {(x['rule'], x['level']) for x in self.lint.lint_item({'hook': hook, 'sub': '', 'cta': ''}, None, self.guards)}
        self.assertFalse([r for r in found('SHOULD YOU SILENCE UNKNOWN CALLERS?') if r[0] == 'outcome_promise'])
        self.assertIn(('outcome_promise', 'warn'), found('Your phone goes silent today'))   # Max 06.11.2026: разрешено его словом — только предупреждение

    def test_etalon_refuses_without_meaning(self):
        import argparse
        import tempfile
        import etalon as E
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            folder = E._folder(state, 't1')
            folder.mkdir(parents=True)
            (folder / 'etalon.json').write_text('{}', encoding='utf-8')
            with self.assertRaises(ValueError):
                E.meaning_link(argparse.Namespace(meaning='', no_meaning=''), 't1', state)
            with self.assertRaises(ValueError):
                E.meaning_link(argparse.Namespace(meaning='hollow_stop', no_meaning=''), 't1', state)
            self.assertIsNone(E.meaning_link(argparse.Namespace(meaning='', no_meaning='старый образец'), 't1', state))
            saved = json.loads((folder / 'etalon.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['no_meaning'], 'старый образец')


class DraftTest(unittest.TestCase):
    def test_draft_uses_prompt_and_does_not_touch_cards(self):
        data = meaning.load()
        before = json.dumps(data['cards'], ensure_ascii=False, sort_keys=True)
        seen = {}

        def fake(prompt, images, **kw):
            seen.update(prompt=prompt, images=images, kw=kw)
            return {'json': {'verdict': 'take'}, 'cost': 0.03, 'model': kw.get('model')}

        res = meaning.draft(data, 'ref.jpg', 'WORDS ON THE AD', card_id='x', run=fake)
        self.assertEqual(res['json']['verdict'], 'take')
        self.assertIn('WORDS ON THE AD', seen['prompt'])
        self.assertNotIn('{{', seen['prompt'])
        self.assertEqual(seen['images'], ['ref.jpg'])
        self.assertEqual(seen['kw']['model'], meaning.DRAFT_MODEL)
        self.assertEqual(json.dumps(data['cards'], ensure_ascii=False, sort_keys=True), before)


class BannerTest(unittest.TestCase):
    """Правила навыка banner-copy (Max 05.11.2026): лимиты слов, режимы, тип хука, мотивация, имитация."""

    def lines_card(self, **lines):
        return base_card(directions=[direction('SP', lines=lines)])

    def test_word_count_like_a_person(self):
        self.assertEqual(meaning.word_count('Yes: hang up and call 1-800-MEDICARE.'), 6)
        self.assertEqual(meaning.word_count('STOP FILLING OUT OPT-OUT FORMS'), 5)
        self.assertEqual(meaning.word_count(' — · '), 0)
        self.assertEqual(meaning.word_count(None), 0)

    def test_limits_block_at_the_edge(self):
        limits = meaning.banner_rules()['limits']
        word = 'w '
        ok = self.lines_card(head=word * limits['hook_max'], sub=word * limits['sub_max'], cta=word * limits['cta_max'])
        self.assertFalse({'hook_too_long', 'sub_too_long', 'cta_too_long'} & rules_of(ok))
        bad = self.lines_card(head=word * (limits['hook_max'] + 1), sub=word * (limits['sub_max'] + 1), cta=word * (limits['cta_max'] + 1))
        self.assertTrue({'hook_too_long', 'sub_too_long', 'cta_too_long'} <= rules_of(bad))

    def test_total_is_only_a_warning(self):
        limits = meaning.banner_rules()['limits']
        card = self.lines_card(head='w ' * limits['hook_max'], sub='w ' * limits['sub_max'], cta='w ' * limits['cta_max'])
        found = [f for f in meaning.check_card(card) if f['rule'] == 'total_long']
        self.assertEqual([f['level'] for f in found], ['warn'])

    def test_parts_of_a_multi_block_ad_are_summed(self):
        limits = meaning.banner_rules()['limits']
        half = limits['hook_max'] // 2 + 1
        card = self.lines_card(bubble1='w ' * half, bubble2='w ' * half, cta='go')
        self.assertIn('hook_too_long', rules_of(card))

    def test_card_can_change_role_of_a_line(self):
        limits = meaning.banner_rules()['limits']
        lines = dict(struck='w ' * limits['hook_max'], head='w ' * 3, cta='go')
        card = self.lines_card(**lines)
        self.assertIn('hook_too_long', rules_of(card))
        card['copy_roles'] = {'head': 'sub'}
        self.assertNotIn('hook_too_long', rules_of(card))

    def test_picture_words_are_not_copy(self):
        parts = meaning.copy_parts({'head': 'H', 'screen': 'long words on a phone screen', 'source': 'Pew', 'rows': ['H'], 'tag': 'Trending', 'figures': 5, 'cta': 'Go'})
        self.assertEqual(parts, {'hook': ['H'], 'sub': [], 'cta': ['Go'], 'body': []})

    def test_cta_is_required(self):
        self.assertIn('cta_missing', rules_of(self.lines_card(head='H', sub='S')))

    def test_two_buttons_are_checked_one_by_one(self):
        limits = meaning.banner_rules()['limits']
        card = self.lines_card(head='H', cta='w ' * limits['cta_max'], card_btn='w ' * (limits['cta_max'] + 1))
        self.assertIn('cta_too_long', rules_of(card))

    def test_mode_rules(self):
        self.assertIn('mode_missing', rules_of(base_card(mode='')))
        self.assertIn('ref_market_missing', rules_of(base_card(ref_market='')))
        # копия 1:1 с чужого рынка и есть «взял обложку» Никиты
        self.assertIn('mode_b_other_market', rules_of(base_card(mode='B', ref_market='other')))
        self.assertNotIn('mode_b_other_market', rules_of(base_card(mode='B', ref_market='ours')))
        self.assertIn('mode_c_no_analysis', rules_of(base_card(mode='C', ref_market='own_winner')))
        self.assertIn('mode_c_no_analysis', rules_of(base_card(mode='C', ref_market='other', what_worked='разбор')))
        self.assertNotIn('mode_c_no_analysis', rules_of(base_card(mode='C', ref_market='own_winner', what_worked='разбор')))

    def test_hook_type_and_motivation_come_from_the_lists(self):
        self.assertIn('hook_type_missing', rules_of(base_card(directions=[direction('SP', hook_type='')])))
        self.assertIn('hook_type_missing', rules_of(base_card(directions=[direction('SP', hook_type='придумал')])))
        self.assertIn('motivation_missing', rules_of(base_card(directions=[direction('SP', motivation=None)])))

    def test_imitation_on_screen(self):
        fake = self.lines_card(head='H', cta='Go', screen='Medicare')
        self.assertIn('imitation', rules_of(fake))
        marked = self.lines_card(head='H', cta='Go', screen="Says It's Medicare")
        self.assertNotIn('imitation', rules_of(marked))
        other = self.lines_card(head='H', cta='Go', screen='Stranger With A List')
        self.assertNotIn('imitation', rules_of(other))

    def test_one_word_variation_warns(self):
        card = base_card(directions=[direction('SP', head='Is that toll text real?'), direction('SC', head='Is that package text real?')])
        found = [f for f in meaning.check_card(card) if f['rule'] == 'one_word_variation']
        self.assertEqual([f['level'] for f in found], ['warn'])
        card = base_card(directions=[direction('SP', head='Is that toll text real?'), direction('SC', head='Who can buy your number?')])
        self.assertNotIn('one_word_variation', rules_of(card))

    def test_few_motivations_warn_in_card_and_in_batch(self):
        same = base_card(directions=[direction(d) for d in ('SP', 'SC', 'LK')])
        self.assertIn('few_motivations', rules_of(same))
        three = base_card(directions=[direction('SP', motivation='curiosity'), direction('SC', motivation='de_risk'), direction('LK', motivation='indignation')])
        self.assertNotIn('few_motivations', rules_of(three))
        batch = {'cards': [base_card(id='c%d' % i) for i in range(3)]}
        self.assertTrue([f for f in meaning.check_all(batch) if f['rule'] == 'few_motivations' and f['where'] == 'cards'])

    def test_prompt_carries_the_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_fixture(tmp)
            (root / 'presets' / 'meaning_read.md').write_text('{{BANNER}}\n{{REF_TEXT}}', encoding='utf-8')
            text = meaning.draft_prompt(meaning.load(root), 'R', root=root)
        self.assertIn('At most 12 words'.lower(), text.lower())
        self.assertIn('question-provocation', text)
        self.assertIn('someone_else_does_it', text)
        self.assertNotIn('{{', text)

    def test_table_rows_from_live_cards(self):
        rows = meaning.banner_rows(meaning.load())
        self.assertGreaterEqual(len(rows), 30)
        limits = meaning.banner_rules()['limits']
        for row in rows:
            self.assertTrue(row['hook'] and row['cta'] and row['hook_type'] and row['motivation'], row['id'])
            self.assertLessEqual(max(meaning.word_count(x) for x in row['cta'].split(' / ')), limits['cta_max'], row['id'])
        self.assertGreaterEqual(len({r['motivation'] for r in rows}), meaning.banner_rules()['min_motivations_in_series'])

    def test_unknown_field_and_bad_role_cannot_dodge_the_limit(self):
        long_text = 'w ' * 30
        self.assertIn('unknown_line_key', rules_of(self.lines_card(headline=long_text, cta='Go')))
        card = self.lines_card(head=long_text, cta='Go')
        card['copy_roles'] = {'head': 'subb'}
        self.assertIn('bad_copy_role', rules_of(card))
        self.assertIn('hook_missing', rules_of(self.lines_card(sub='Only a subtext', cta='Go')))
        self.assertNotIn('unknown_line_key', rules_of(self.lines_card(hook='H', subtext='S', body='Step', cta='Go')))

    def test_mode_lives_on_the_creative(self):
        ref = "You started getting lots of phishing emails? That's interesting..."
        kept = direction('SP', mode='B', lines={'head': "You started getting lots of spam calls? That's interesting...", 'cta': 'Go'})
        changed = direction('SC', mode='B', lines={'head': "They called you by name? That's interesting...", 'cta': 'Go'})
        plain = direction('LK', lines={'head': 'Totally new words here', 'cta': 'Go'})
        card = base_card(mode='A', ref_market='ours', ref_hook=ref, directions=[kept, changed, plain])
        found = [f for f in meaning.check_card(card) if f['rule'] == 'mode_b_hook_changed']
        self.assertEqual([(f['level'], f['where']) for f in found], [('warn', 'SC.lines')])
        self.assertEqual(meaning.effective_mode(card, kept), 'B')
        self.assertEqual(meaning.effective_mode(card, plain), 'A')
        # B у одного креатива с чужого рынка так же запрещён, как и у всей карточки
        self.assertIn('mode_b_other_market', rules_of(base_card(mode='A', ref_market='other', ref_hook=ref, directions=[kept])))
        self.assertIn('ref_hook_missing', rules_of(base_card(mode='A', ref_market='ours', directions=[kept])))

    def test_subject_swap_is_the_point_of_mode_b(self):
        a = direction('SP', mode='B', head='Is that toll text real?')
        b = direction('SC', mode='B', head='Is that package text real?')
        card = base_card(ref_market='ours', ref_hook='Is that toll text real?', directions=[a, b])
        self.assertNotIn('one_word_variation', rules_of(card))

    def test_imitation_looks_at_whole_words_and_all_picture_fields(self):
        for clean in ('First call today', 'Purchase alert', 'Groups', 'Stranger With A List', 'Fake "Medicare" Caller'):
            self.assertNotIn('imitation', rules_of(self.lines_card(head='H', cta='Go', screen=clean)), clean)
        for fake in ('Medicare', 'IRS', 'Cannot verify - Medicare', 'Chase Bank'):
            self.assertIn('imitation', rules_of(self.lines_card(head='H', cta='Go', screen=fake)), fake)
        self.assertIn('imitation', rules_of(self.lines_card(head='H', cta='Go', tag='Medicare season')))
        self.assertIn('imitation', rules_of(self.lines_card(head='H', cta='Go', search='medicare phone number')))

    def test_free_only_on_the_button(self):
        self.assertIn('free_outside_cta', rules_of(self.lines_card(head='Free check for your email', cta='Go')))
        self.assertIn('free_outside_cta', rules_of(self.lines_card(head='H', sub='It is free', cta='Go')))
        self.assertIn('free_outside_cta', rules_of(self.lines_card(head='H', badge='FREE', cta='Go')))
        self.assertNotIn('free_outside_cta', rules_of(self.lines_card(head='H', cta='Free email check')))
        self.assertNotIn('free_outside_cta', rules_of(self.lines_card(head='Freedom', cta='Go')))

    def test_policy_risk_only_warns(self):
        found = [f for f in meaning.check_card(self.lines_card(head='Scared to pick up?', cta='Go')) if f['rule'] == 'policy_risk']
        self.assertEqual([f['level'] for f in found], ['warn'])

    def test_series_rules(self):
        ideas = ['idea %d' % i for i in range(9)]
        self.assertFalse({'series_too_long', 'series_same_visual'} & rules_of(base_card(directions=[direction('SP', series=ideas)])))
        self.assertIn('series_too_long', rules_of(base_card(directions=[direction('SP', series=ideas + ['one more'])])))
        self.assertIn('series_too_long', rules_of(base_card(directions=[direction('SP', series='not a list')])))
        found = [f for f in meaning.check_card(base_card(directions=[direction('SP', series=['a', 'A '])])) if f['rule'] == 'series_same_visual']
        self.assertEqual([f['level'] for f in found], ['warn'])

    def test_meaning_check_and_render_check_agree_on_live_cards(self):
        # 05.11: разбор смысла давал 0 запретов, а сборка картинки падала на тех же строках у 7 креативов из 30
        import etalon
        data = meaning.load()
        for card in data['cards']:
            for entry in card['directions']:
                d = entry['d']
                copy = meaning.card_copy(card, entry)
                result = etalon.check_copy_policy(copy, d, sourced=meaning.entry_sourced(card, entry))
                self.assertTrue(result['ok'], (card['id'], d, entry.get('rev'), result['detail']))
            self.assertEqual([f for f in meaning.lint_card(card) if f['level'] == 'block'], [], card['id'])

    def test_lint_card_sees_what_the_render_sees(self):
        competitor = base_card(directions=[direction('SP', lines={'head': 'H', 'cta': 'Go', 'source': 'Source: Cloaked survey, 2026'})])
        self.assertIn('lint_brand', {f['rule'] for f in meaning.lint_card(competitor)})
        numbers = base_card(directions=[direction('SP', lines={'big': '1 in 5', 'l1': 'Americans get', 'l2': 'a scam text', 'cta': 'Go'})])
        self.assertIn('lint_number_source', {f['rule'] for f in meaning.lint_card(numbers)})
        numbers['evidence'] = [{'claim': 'x', 'source': 'Pew', 'source_for': ['SP']}]
        self.assertNotIn('lint_number_source', {f['rule'] for f in meaning.lint_card(numbers)})

    def test_render_trusts_only_a_source_in_an_approved_card(self):
        import etalon
        texts = {'hook': '1 in 5 Americans get a scam text every day', 'sub': 'x', 'cta': 'Go'}
        self.assertFalse(etalon.check_copy_policy(texts, 'SC')['ok'])
        self.assertTrue(etalon.check_copy_policy(texts, 'SC', sourced=True)['ok'])
        # имя конкурента источник не отменяет
        self.assertFalse(etalon.check_copy_policy(dict(texts, source='Source: Cloaked survey, 2026'), 'SC', sourced=True)['ok'])
        self.assertEqual(etalon._sourced_directions({}), set())
        self.assertEqual(etalon._sourced_directions({'meaning': 'manual_odds'}), set())  # черновик не одобрен

    def test_gate_for_batches(self):
        self.assertEqual(meaning.gate('', 'причина'), {'no_meaning': 'причина'})
        with self.assertRaises(ValueError):
            meaning.gate('', '')
        with self.assertRaises(ValueError):
            meaning.gate('нет_такой', '')
        with self.assertRaises(ValueError):
            meaning.gate('goodrx_trending', '')  # черновик не одобрен

    def test_preset_copy_is_the_skill_text(self):
        text = (Path(meaning.ROOT) / 'presets' / 'banner_copy.md').read_text(encoding='utf-8')
        self.assertIn('name: banner-copy', text)
        self.assertIn('HOOK:    8–12 слов max', text)

