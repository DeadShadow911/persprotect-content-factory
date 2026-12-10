# -*- coding: utf-8 -*-
"""Тесты для static_cards.py: полный цикл от new до variations,
проверка ворот, stale при откате, обязательность note, неизвестные поля,
атомарная запись, report_md на русском.

Все тесты используют временную папку, чтобы не трогать реальное состояние.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import static_cards as sc  # noqa: E402

HERE = Path(sc.__file__).resolve().parent


def _chain(**over):
    """Полная связка смысла с минимально длинными полями (>=15 символов)."""
    chain = {
        'person': 'Одна дома, седьмой незнакомый звонок за день, нервно смотрит на экран.',
        'tension': 'Бесит, что блокировка каждого номера по отдельности не решает проблему.',
        'belief_now': 'Думает, что звонки случайны и блокировка номеров поможет.',
        'belief_after': 'Звонки не прекратятся, пока номер есть на сайтах-брокерах.',
        'picture_job': 'Смартфон на столе показывает бесконечную ленту пропущенных вызовов.',
        'text_job': 'Текст объясняет: сайты продают номер, поэтому звонки не кончаются.',
        'together': 'Бесконечные звонки на экране и проданный номер складываются в картину.',
        'product_link': 'Bad link blocked before it opens',
        'next_step': 'Бесплатная проверка сразу покажет, сколько сайтов продают номер сейчас.',
        'objection': 'Скептик подумает, что ещё один блокировщик не поможет — в ответе суть.',
    }
    chain.update(over)
    return chain


def _full_card(root, cid='fulltest', no_photo=False):
    """Создать карточку и провести через все этапы до указанного.
    
    Возвращает карточку на последнем возможном этапе.
    """
    sc.new_card(root, cid, ref_image='img.jpg', no_photo=no_photo)
    # ref → idea
    sc.advance(root, cid, by='agent')
    sc.set_fields(root, cid, 'idea',
                  {'direction': 'SP',
                   'pattern': 'specific_number',
                   'idea': 'Конкретная цифра утечек мотивирует',
                   'chain': _chain()},
                  by='agent')
    sc.advance(root, cid, by='max',
               evidence='Max одобрил направление идеи для разработки карточки')
    # base
    if not no_photo:
        sc.set_fields(root, cid, 'base',
                      {'base_prompt': 'Фото пожилой женщины на крыльце с телефоном',
                       'base_image': 'bases/foo.png'},
                      by='agent')
        sc.advance(root, cid, by='agent')
    # render
    if not no_photo:
        sc.set_fields(root, cid, 'render',
                      {'image': 'renders/foo.png',
                       'lines': {'headline': 'Stop spam calls',
                                 'sub': 'Your number is being sold',
                                 'cta': 'Start now'}},
                      by='agent')
    else:
        sc.set_fields(root, cid, 'render',
                      {'image': 'renders/foo.png',
                       'lines': {'headline': 'Stop spam calls',
                                 'sub': 'Your number is being sold',
                                 'cta': 'Start now'}},
                      by='agent')
    sc.advance(root, cid, by='agent')
    # critic
    sc.set_fields(root, cid, 'critic',
                  {'critic': {'score': 8.5, 'status': 'pass',
                               'broken': [], 'attack': '', 'fix': ''}},
                  by='critic_model')
    sc.advance(root, cid, by='max',
               evidence='Max одобрил финальный вариант для запуска')
    # approved → variations
    sc.advance(root, cid, by='max',
               evidence='Max подтвердил запуск всех вариаций этой карточки')
    return sc.load(root, cid)


class TestStaticCards(unittest.TestCase):
    """Базовые проверки создания, загрузки, сохранения, списка."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_new_card_basic(self):
        card = sc.new_card(self._state(), 'test1', ref_image='refs/foo.jpg',
                           ref_note='яркий пример с цифрой')
        self.assertEqual(card['id'], 'test1')
        self.assertEqual(card['stage'], 'ref')
        self.assertEqual(card['ref_image'], 'refs/foo.jpg')
        self.assertEqual(card['ref_note'], 'яркий пример с цифрой')
        self.assertIsNone(card.get('ref_score'))
        self.assertEqual(card['ref_url'], '')
        self.assertFalse(card['no_photo'])
        self.assertEqual(len(card['history']), 1)
        self.assertEqual(card['history'][0]['action'], 'created')
        # Файл создан
        self.assertTrue((sc._card_dir(self._state()) / 'test1.json').exists())

    def test_new_card_existing_id_raises(self):
        sc.new_card(self._state(), 'dup', ref_image='x.jpg')
        with self.assertRaises(ValueError):
            sc.new_card(self._state(), 'dup', ref_image='y.jpg')

    def test_new_card_invalid_id_raises(self):
        with self.assertRaises(ValueError):
            sc.new_card(self._state(), 'bad id!', ref_image='x.jpg')  # пробел
        with self.assertRaises(ValueError):
            sc.new_card(self._state(), '', ref_image='x.jpg')  # пусто

    def test_new_card_id_with_hyphen_underscore(self):
        card = sc.new_card(self._state(), 'goodrx_SP_v2', ref_image='x.jpg')
        self.assertEqual(card['id'], 'goodrx_SP_v2')

    def test_load_nonexistent_raises(self):
        with self.assertRaises(ValueError):
            sc.load(self._state(), 'nonexistent')

    def test_load_and_save(self):
        card = sc.new_card(self._state(), 'save_test', ref_image='img.jpg')
        card['ref_note'] = 'обновлённая заметка'
        sc.save(self._state(), card)
        loaded = sc.load(self._state(), 'save_test')
        self.assertEqual(loaded['ref_note'], 'обновлённая заметка')

    def test_list_cards(self):
        sc.new_card(self._state(), 'a', ref_image='a.jpg')
        sc.new_card(self._state(), 'b', ref_image='b.jpg')
        cards = sc.list_cards(self._state())
        self.assertEqual(len(cards), 2)
        ids = {c['id'] for c in cards}
        self.assertEqual(ids, {'a', 'b'})

    def test_list_cards_empty_dir(self):
        cards = sc.list_cards(self._state())
        self.assertEqual(cards, [])

    def test_list_cards_non_existent_state(self):
        cards = sc.list_cards(self.tmp / 'nonexistent')
        self.assertEqual(cards, [])

    def test_new_card_no_photo(self):
        card = sc.new_card(self._state(), 'nophoto', ref_image='x.jpg', no_photo=True)
        self.assertTrue(card['no_photo'])

    def test_new_card_with_ref_url_and_score(self):
        card = sc.new_card(self._state(), 'urlcard', ref_image='x.jpg',
                           ref_url='https://example.com/ad', ref_score=8.5)
        self.assertEqual(card['ref_url'], 'https://example.com/ad')
        self.assertEqual(card['ref_score'], 8.5)


class TestSetFields(unittest.TestCase):
    """Проверка set_fields: известные поля, откат, stale."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)
        self.card = sc.new_card(self._state(), 'settest', ref_image='img.jpg')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_set_fields_on_current_stage(self):
        sc.set_fields(self._state(), 'settest', 'ref',
                      {'ref_url': 'https://example.com', 'ref_note': 'хороший образец'},
                      by='agent')
        card = sc.load(self._state(), 'settest')
        self.assertEqual(card['ref_url'], 'https://example.com')
        self.assertEqual(card['ref_note'], 'хороший образец')
        self.assertEqual(card['stage'], 'ref')  # этап не изменился

    def test_set_unknown_field_raises(self):
        with self.assertRaises(ValueError):
            sc.set_fields(self._state(), 'settest', 'ref',
                          {'nonexistent_field': 'value'}, by='agent')

    def test_set_field_for_future_stage_raises(self):
        """Попытка заполнить поля будущего этапа (idea) когда мы на ref — ValueError."""
        with self.assertRaises(ValueError):
            sc.set_fields(self._state(), 'settest', 'idea',
                          {'direction': 'SP'}, by='agent')

    def test_set_fields_earlier_stage_rolls_back_and_stale(self):
        """Если заполнить поля более раннего этапа — карточка откатывается,
        а данные поздних этапов помечаются stale: true."""
        # Сначала переведём на idea
        sc.advance(self._state(), 'settest', by='agent')
        # Заполним idea поля
        sc.set_fields(self._state(), 'settest', 'idea',
                      {'direction': 'SP',
                       'pattern': 'specific_number',
                       'idea': 'Цифра мотивирует действовать',
                       'chain': _chain()},
                      by='agent')
        # Принудительно переведём на base (через set stage)
        card = sc.load(self._state(), 'settest')
        card['stage'] = 'base'
        sc.save(self._state(), card)
        # Теперь правим ref (ранний этап)
        sc.set_fields(self._state(), 'settest', 'ref',
                      {'ref_note': 'уточнённый образец'}, by='max')
        card = sc.load(self._state(), 'settest')
        self.assertEqual(card['stage'], 'ref')
        # данные остались, но считаются устаревшими
        self.assertEqual(card.get('chain'), _chain())
        self.assertEqual(card.get('idea'), 'Цифра мотивирует действовать')
        self.assertIn('chain', card['stale_fields'])
        self.assertIn('idea', card['stale_fields'])

    def test_set_fields_same_stage_on_advanced_card_allowed(self):
        """Можно заполнять поля текущего этапа."""
        sc.advance(self._state(), 'settest', by='agent')
        sc.set_fields(self._state(), 'settest', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'id', 'chain': _chain()},
                      by='agent')
        card = sc.load(self._state(), 'settest')
        self.assertEqual(card['stage'], 'idea')

    def test_set_fields_with_history(self):
        sc.set_fields(self._state(), 'settest', 'ref',
                      {'ref_note': 'заметка'}, by='agent')
        card = sc.load(self._state(), 'settest')
        self.assertEqual(len(card['history']), 2)  # created + set_fields
        self.assertEqual(card['history'][1]['action'], 'set_fields')
        self.assertIn('ref_note', card['history'][1]['note'])


class TestAdvance(unittest.TestCase):
    """Проверка перехода между этапами."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_advance_ref_to_idea(self):
        sc.new_card(self._state(), 'simple', ref_image='img.jpg')
        card = sc.advance(self._state(), 'simple', by='agent')
        self.assertEqual(card['stage'], 'idea')

    def test_advance_fails_if_missing(self):
        sc.new_card(self._state(), 'miss', ref_image='img.jpg')
        sc.advance(self._state(), 'miss', by='agent')
        # Теперь пытаемся перейти на base без idea полей
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'miss', by='max', evidence='X' * 20)

    def test_advance_idea_to_base_needs_max_and_evidence(self):
        sc.new_card(self._state(), 'needs', ref_image='img.jpg')
        sc.advance(self._state(), 'needs', by='agent')
        sc.set_fields(self._state(), 'needs', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Идея про цифру',
                       'chain': _chain()},
                      by='agent')
        # Без evidence
        with self.assertRaises(ValueError) as ctx:
            sc.advance(self._state(), 'needs', by='max', evidence='')
        self.assertIn('evidence', str(ctx.exception))
        # С evidence но не max
        with self.assertRaises(ValueError) as ctx:
            sc.advance(self._state(), 'needs', by='agent',
                       evidence='Max сказал: годится, идём дальше')
        self.assertIn('max', str(ctx.exception))
        # Правильный переход
        card = sc.advance(self._state(), 'needs', by='max',
                          evidence='Max сказал: годится, идём дальше')
        self.assertEqual(card['stage'], 'base')

    def test_advance_idea_to_render_with_no_photo_skips_base(self):
        """no_photo пропускает основу."""
        sc.new_card(self._state(), 'np', ref_image='img.jpg', no_photo=True)
        sc.advance(self._state(), 'np', by='agent')
        sc.set_fields(self._state(), 'np', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Идея',
                       'chain': _chain()},
                      by='agent')
        card = sc.advance(self._state(), 'np', by='max',
                          evidence='Max одобряет идею для текстового креатива')
        # Сразу на render, минуя base
        self.assertEqual(card['stage'], 'render')

    def test_advance_critic_to_approved_needs_max_and_evidence(self):
        sc.new_card(self._state(), 'crit', ref_image='img.jpg')
        sc.advance(self._state(), 'crit', by='agent')
        sc.set_fields(self._state(), 'crit', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Идея', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'crit', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'crit', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'crit', by='agent')
        sc.set_fields(self._state(), 'crit', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'crit', by='agent')
        sc.set_fields(self._state(), 'crit', 'critic',
                      {'critic': {'score': 8.0, 'status': 'pass'}},
                      by='model')
        # Теперь на critic, пробуем неверные переходы
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'crit', by='agent')
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'crit', by='max', evidence='коротко')
        # Правильный
        card = sc.advance(self._state(), 'crit', by='max',
                          evidence='Max одобрил карточку после критики')
        self.assertEqual(card['stage'], 'approved')

    def test_advance_approved_to_variations_needs_max_and_evidence(self):
        sc.new_card(self._state(), 'appr', ref_image='img.jpg')
        sc.advance(self._state(), 'appr', by='agent')
        sc.set_fields(self._state(), 'appr', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Идея', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'appr', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'appr', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'appr', by='agent')
        sc.set_fields(self._state(), 'appr', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'appr', by='agent')
        sc.set_fields(self._state(), 'appr', 'critic',
                      {'critic': {'score': 8.0, 'status': 'pass'}},
                      by='model')
        sc.advance(self._state(), 'appr', by='max', evidence='X' * 20)
        # Теперь на approved, пробуем неверные переходы
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'appr', by='agent')
        # Правильный
        card = sc.advance(self._state(), 'appr', by='max',
                          evidence='Max разрешил размножать эту карточку')
        self.assertEqual(card['stage'], 'variations')

    def test_advance_last_stage_raises(self):
        """На variations advance уже невозможен."""
        _full_card(self._state(), 'last')
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'last', by='max',
                       evidence='ещё раз')

    def test_advance_full_cycle(self):
        """Полный путь от ref до variations."""
        sc.new_card(self._state(), 'full', ref_image='img.jpg',
                    ref_note='пример с цифрой')

        # ref → idea
        card = sc.advance(self._state(), 'full', by='agent')
        self.assertEqual(card['stage'], 'idea')

        # Заполняем idea поля
        sc.set_fields(self._state(), 'full', 'idea',
                      {'direction': 'SP',
                       'pattern': 'specific_number',
                       'idea': 'Конкретная цифра мотивирует',
                       'chain': _chain()},
                      by='agent')
        # idea → base (нужен max и evidence)
        card = sc.advance(self._state(), 'full', by='max',
                          evidence='Max одобрил направление идеи для разработки')
        self.assertEqual(card['stage'], 'base')

        # base → render
        sc.set_fields(self._state(), 'full', 'base',
                      {'base_prompt': 'фото пожилой женщины на крыльце',
                       'base_image': 'bases/foo.png'},
                      by='agent')
        card = sc.advance(self._state(), 'full', by='agent')
        self.assertEqual(card['stage'], 'render')

        # render → critic
        sc.set_fields(self._state(), 'full', 'render',
                      {'image': 'renders/final.png',
                       'lines': {'headline': 'Stop spam calls',
                                 'sub': 'Your number is being sold',
                                 'cta': 'Start now'}},
                      by='agent')
        card = sc.advance(self._state(), 'full', by='agent')
        self.assertEqual(card['stage'], 'critic')

        # critic → approved (max + evidence)
        sc.set_fields(self._state(), 'full', 'critic',
                      {'critic': {'score': 9.0, 'status': 'pass',
                                   'broken': [], 'attack': '', 'fix': ''}},
                      by='critic_model')
        card = sc.advance(self._state(), 'full', by='max',
                          evidence='Max одобрил финальный вариант карточки для запуска')
        self.assertEqual(card['stage'], 'approved')

        # approved → variations (max + evidence)
        card = sc.advance(self._state(), 'full', by='max',
                          evidence='Max разрешил размножать карточку для всех форматов')
        self.assertEqual(card['stage'], 'variations')

    def test_advance_saves_evidence_in_card(self):
        """Evidence и approved_by сохраняются при переходе на approved/variations."""
        sc.new_card(self._state(), 'ev', ref_image='img.jpg')
        sc.advance(self._state(), 'ev', by='agent')
        sc.set_fields(self._state(), 'ev', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Цифра утечек',
                       'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'ev', by='max',
                   evidence='Max одобрил идею для разработки')
        # На base evidence не сохраняется
        card = sc.load(self._state(), 'ev')
        self.assertNotIn('evidence', card)
        # Проходим дальше до approved
        sc.set_fields(self._state(), 'ev', 'base',
                      {'base_prompt': 'prompt', 'base_image': 'img.png'},
                      by='agent')
        sc.advance(self._state(), 'ev', by='agent')
        sc.set_fields(self._state(), 'ev', 'render',
                      {'image': 'img.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'ev', by='agent')
        sc.set_fields(self._state(), 'ev', 'critic',
                      {'critic': {'score': 5, 'status': 'weak'}},
                      by='critic')
        card = sc.advance(self._state(), 'ev', by='max',
                          evidence='Max одобрил этот вариант для запуска в производство')
        self.assertIn('evidence', card)
        self.assertIn('approved_by', card)


class TestBack(unittest.TestCase):
    """Проверка возврата на ранний этап."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_back_without_note_raises(self):
        sc.new_card(self._state(), 'backtest', ref_image='img.jpg')
        sc.advance(self._state(), 'backtest', by='agent')
        with self.assertRaises(ValueError):
            sc.back(self._state(), 'backtest', 'ref', by='max', note='')

    def test_back_to_same_stage_raises(self):
        sc.new_card(self._state(), 'b2', ref_image='img.jpg')
        # текущий этап ref, пытаемся вернуться на ref
        with self.assertRaises(ValueError):
            sc.back(self._state(), 'b2', 'ref', by='max', note='причина')

    def test_back_to_later_stage_raises(self):
        sc.new_card(self._state(), 'b3', ref_image='img.jpg')
        sc.advance(self._state(), 'b3', by='agent')
        # текущий этап idea, пытаемся вернуться на idea (тот же)
        with self.assertRaises(ValueError):
            sc.back(self._state(), 'b3', 'idea', by='max', note='причина')
        # пытаемся вернуться на base (позже)
        with self.assertRaises(ValueError):
            sc.back(self._state(), 'b3', 'base', by='max', note='причина')

    def test_back_to_earlier_stage_ok(self):
        sc.new_card(self._state(), 'b4', ref_image='img.jpg')
        sc.advance(self._state(), 'b4', by='agent')
        # возврат на ref — ok
        card = sc.back(self._state(), 'b4', 'ref', by='max', note='образец не подходит')
        self.assertEqual(card['stage'], 'ref')

    def test_back_stores_note_and_history(self):
        sc.new_card(self._state(), 'b5', ref_image='img.jpg')
        sc.advance(self._state(), 'b5', by='agent')
        card = sc.back(self._state(), 'b5', 'ref', by='max',
                       note='образец не подходит по тону')
        self.assertEqual(card['stage'], 'ref')
        last = card['history'][-1]
        self.assertEqual(last['action'], 'back')
        self.assertEqual(last['note'], 'образец не подходит по тону')

    def test_back_sets_stale_on_later_data(self):
        sc.new_card(self._state(), 'b6', ref_image='img.jpg')
        sc.advance(self._state(), 'b6', by='agent')
        sc.set_fields(self._state(), 'b6', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Сфокусироваться на утечке данных',
                       'chain': _chain()},
                      by='agent')
        # перепрыгнем на render (для теста)
        card = sc.load(self._state(), 'b6')
        card['stage'] = 'render'
        card['image'] = 'img.png'
        card['lines'] = {'headline': 'H', 'sub': 'S', 'cta': 'C'}
        sc.save(self._state(), card)
        # Возврат на ref
        card = sc.back(self._state(), 'b6', 'ref', by='max',
                       note='начинаем заново с другим образцом')
        self.assertEqual(card['stage'], 'ref')
        # Данные остались в файле, но устарели
        self.assertEqual(card.get('image'), 'img.png')
        self.assertEqual(card.get('lines'), {'headline': 'H', 'sub': 'S', 'cta': 'C'})
        for key in ('chain', 'idea', 'image', 'lines'):
            self.assertIn(key, card['stale_fields'])

    def test_stale_field_is_not_ready(self):
        """После возврата на основу старая сборка не проходит этап, пока её не заменят."""
        sc.new_card(self._state(), 'b7', ref_image='img.jpg')
        card = sc.load(self._state(), 'b7')
        card.update(stage='critic', base_prompt='p', base_image='b.png', image='img.png', lines={'headline': 'H', 'sub': 'S', 'cta': 'C'}, critic={'score': 5, 'status': 'weak'})
        sc.save(self._state(), card)
        sc.back(self._state(), 'b7', 'base', by='max', note='основа не подходит')
        sc.advance(self._state(), 'b7', by='agent')
        card = sc.load(self._state(), 'b7')
        self.assertEqual(card['stage'], 'render')
        self.assertTrue(any('image' in m for m in sc.missing(card)))
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'b7', by='agent')
        sc.set_fields(self._state(), 'b7', 'render', {'image': 'new.png', 'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}}, by='agent')
        self.assertEqual(sc.missing(sc.load(self._state(), 'b7')), [])

    def test_no_photo_cannot_skip_max_gate(self):
        """Карточка без фото идёт с идеи на сборку, но слово Max всё равно нужно."""
        sc.new_card(self._state(), 'b8', ref_image='img.jpg', no_photo=True)
        sc.advance(self._state(), 'b8', by='agent')
        sc.set_fields(self._state(), 'b8', 'idea', {'direction': 'SP', 'pattern': 'how_to', 'idea': 'Простая мысль креатива', 'chain': _chain()}, by='agent')
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'b8', by='agent')
        card = sc.advance(self._state(), 'b8', by='max', evidence='Max сказал делаем эту идею')
        self.assertEqual(card['stage'], 'render')

    def test_back_revokes_approval(self):
        """Возврат с одобренного этапа требует нового слова Max."""
        sc.new_card(self._state(), 'b9', ref_image='img.jpg')
        card = sc.load(self._state(), 'b9')
        card.update(stage='approved', approved_by='max', evidence='Max сказал одобряю эту версию', critic={'score': 8, 'status': 'pass'})
        sc.save(self._state(), card)
        sc.back(self._state(), 'b9', 'critic', by='max', note='нужно ещё раз посмотреть')
        card = sc.load(self._state(), 'b9')
        self.assertIn('evidence', card['stale_fields'])
        self.assertIn('approved_by', card['stale_fields'])
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'b9', by='agent')


class TestBoard(unittest.TestCase):
    """Проверка доски."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_board_groups_by_stage(self):
        sc.new_card(self._state(), 'c1', ref_image='a.jpg')
        sc.new_card(self._state(), 'c2', ref_image='b.jpg')
        sc.new_card(self._state(), 'c3', ref_image='c.jpg')
        sc.advance(self._state(), 'c2', by='agent')
        b = sc.board(self._state())
        self.assertIn('ref', b)
        self.assertIn('idea', b)
        self.assertEqual(len(b['ref']), 2)  # c1, c3
        self.assertEqual(len(b['idea']), 1)  # c2

    def test_board_excludes_history(self):
        sc.new_card(self._state(), 'x', ref_image='x.jpg')
        b = sc.board(self._state())
        for stage_list in b.values():
            for item in stage_list:
                self.assertNotIn('history', item)


class TestMissing(unittest.TestCase):
    """Проверка missing() на разных этапах."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def _card_with_stage(self, stage, **extra):
        card = sc.new_card(self._state(), 'mtest', ref_image='img.jpg')
        card['stage'] = stage
        card.update(extra)
        sc.save(self._state(), card)
        return card

    def test_missing_ref_no_image(self):
        card = sc.new_card(self._state(), 'noimg', ref_image='')
        issues = sc.missing(card)
        self.assertTrue(any('ref_image' in i for i in issues))

    def test_missing_ref_ok(self):
        card = sc.new_card(self._state(), 'ok', ref_image='img.jpg')
        self.assertEqual(sc.missing(card), [])

    def test_missing_idea_no_direction(self):
        card = self._card_with_stage('idea', direction='', pattern='none',
                                     pattern_why='почему', idea='тест',
                                     chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('direction' in i for i in issues))

    def test_missing_idea_wrong_direction(self):
        card = self._card_with_stage('idea', direction='XX', pattern='none',
                                     pattern_why='почему', idea='тест',
                                     chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('direction' in i for i in issues))

    def test_missing_idea_no_pattern(self):
        card = self._card_with_stage('idea', direction='SP', pattern='',
                                     idea='тест', chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('pattern' in i for i in issues))

    def test_missing_idea_pattern_none_no_why(self):
        card = self._card_with_stage('idea', direction='SP', pattern='none',
                                     pattern_why='', idea='тест',
                                     chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('pattern_why' in i for i in issues))

    def test_missing_idea_pattern_invalid(self):
        card = self._card_with_stage('idea', direction='SP',
                                     pattern='nonexistent_pattern',
                                     idea='тест', chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('pattern' in i for i in issues))

    def test_missing_idea_no_idea(self):
        card = self._card_with_stage('idea', direction='SP', pattern='none',
                                     pattern_why='потому', idea='',
                                     chain=_chain())
        issues = sc.missing(card)
        self.assertTrue(any('idea' in i for i in issues))

    def test_missing_idea_short_chain_field(self):
        chain = _chain(person='short')
        card = self._card_with_stage('idea', direction='SP', pattern='none',
                                     pattern_why='потому', idea='тест',
                                     chain=chain)
        issues = sc.missing(card)
        self.assertTrue(any('chain.person' in i for i in issues))

    def test_missing_idea_duplicate_chain_fields(self):
        chain = _chain()
        chain['tension'] = chain['person']  # дубликат
        card = self._card_with_stage('idea', direction='SP', pattern='none',
                                     pattern_why='потому', idea='тест',
                                     chain=chain)
        issues = sc.missing(card)
        self.assertTrue(any('повторяются' in i or 'person' in i for i in issues))

    def test_missing_idea_chain_not_dict(self):
        card = self._card_with_stage('idea', direction='SP', pattern='none',
                                     pattern_why='потому', idea='тест',
                                     chain='not a dict')
        issues = sc.missing(card)
        self.assertTrue(any('chain' in i for i in issues))

    def test_missing_base_no_prompt(self):
        card = self._card_with_stage('base', base_prompt='', base_image='x.jpg',
                                     no_photo=False)
        issues = sc.missing(card)
        self.assertTrue(any('base_prompt' in i for i in issues))

    def test_missing_base_no_image(self):
        card = self._card_with_stage('base', base_prompt='prompt', base_image='',
                                     no_photo=False)
        issues = sc.missing(card)
        self.assertTrue(any('base_image' in i for i in issues))

    def test_missing_base_with_no_photo(self):
        card = self._card_with_stage('base', base_prompt='', base_image='',
                                     no_photo=True)
        self.assertEqual(sc.missing(card), [])

    def test_missing_render_no_image(self):
        card = self._card_with_stage('render', image='', lines={'headline': 'H',
                                     'sub': 'S', 'cta': 'C'})
        issues = sc.missing(card)
        self.assertTrue(any('image' in i for i in issues))

    def test_missing_render_no_lines(self):
        card = self._card_with_stage('render', image='img.png', lines={})
        issues = sc.missing(card)
        self.assertTrue(any('headline' in i or 'sub' in i or 'cta' in i for i in issues))

    def test_missing_render_ok(self):
        card = self._card_with_stage('render', image='img.png',
                                     lines={'headline': 'H', 'sub': 'S', 'cta': 'C'})
        self.assertEqual(sc.missing(card), [])

    def test_missing_critic_no_critic(self):
        card = self._card_with_stage('critic', critic={})
        issues = sc.missing(card)
        self.assertTrue(any('critic' in i for i in issues))

    def test_missing_critic_no_score(self):
        card = self._card_with_stage('critic', critic={'status': 'pass'})
        issues = sc.missing(card)
        self.assertTrue(any('score' in i for i in issues))

    def test_missing_critic_ok(self):
        card = self._card_with_stage('critic', critic={'score': 8.5, 'status': 'pass'})
        self.assertEqual(sc.missing(card), [])

    def test_missing_approved_no_approved_by(self):
        card = self._card_with_stage('approved', approved_by='', evidence='длинное_evidence')
        issues = sc.missing(card)
        self.assertTrue(any('approved_by' in i for i in issues))

    def test_missing_approved_no_evidence(self):
        card = self._card_with_stage('approved', approved_by='max', evidence='')
        issues = sc.missing(card)
        self.assertTrue(any('evidence' in i for i in issues))

    def test_missing_approved_ok(self):
        card = self._card_with_stage('approved', approved_by='max',
                                     evidence='Max одобрил эту креативную идею')
        self.assertEqual(sc.missing(card), [])

    def test_missing_variations_always_ok(self):
        card = self._card_with_stage('variations')
        self.assertEqual(sc.missing(card), [])

    def test_missing_sees_empty_chain_fields(self):
        """missing видит пустые поля связки."""
        sc.new_card(self._state(), 'empty_chain', ref_image='img.jpg')
        sc.advance(self._state(), 'empty_chain', by='agent')
        sc.set_fields(self._state(), 'empty_chain', 'idea',
                      {'direction': 'SP',
                       'pattern': 'none',
                       'pattern_why': 'потому что уникальный случай',
                       'idea': 'Идея',
                       'chain': {f: '' for f in sc.CHAIN_FIELDS}},
                      by='agent')
        card = sc.load(self._state(), 'empty_chain')
        self.assertEqual(card['stage'], 'idea')
        issues = sc.missing(card)
        chain_issues = [i for i in issues if 'chain.' in i]
        self.assertEqual(len(chain_issues), len(sc.CHAIN_FIELDS))


class TestReportMd(unittest.TestCase):
    """Проверка отчёта на русском."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def _full_card(self, cid, no_photo=False):
        """Создать и провести карточку через все этапы."""
        return _full_card(self._state(), cid, no_photo=no_photo)

    def test_report_md_contains_russian_stages(self):
        """Создаём карточки на разных этапах, чтобы все этапы попали в отчёт."""
        sc.new_card(self._state(), 'r1', ref_image='img.jpg')  # ref
        sc.new_card(self._state(), 'r2', ref_image='img.jpg')  # -> idea
        sc.advance(self._state(), 'r2', by='agent')
        sc.set_fields(self._state(), 'r2', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'тест', 'chain': _chain()},
                      by='agent')
        # r3 на base (через advance идеи)
        sc.new_card(self._state(), 'r3', ref_image='img.jpg')
        sc.advance(self._state(), 'r3', by='agent')
        sc.set_fields(self._state(), 'r3', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'тест', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'r3', by='max',
                   evidence='Max одобрил идею для карточки r3')
        sc.set_fields(self._state(), 'r3', 'base',
                      {'base_prompt': 'prompt', 'base_image': 'img.png'},
                      by='agent')
        # r4 на render
        self._full_card('r4')  # проходит все этапы до variations
        # Для этапов сборка, критик, одобрено, размножение — создадим отдельные
        sc.new_card(self._state(), 'r_render', ref_image='img.jpg')
        sc.advance(self._state(), 'r_render', by='agent')
        sc.set_fields(self._state(), 'r_render', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'тест', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'r_render', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'r_render', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'r_render', by='agent')
        sc.set_fields(self._state(), 'r_render', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        # r_critic
        sc.new_card(self._state(), 'r_critic', ref_image='img.jpg')
        sc.advance(self._state(), 'r_critic', by='agent')
        sc.set_fields(self._state(), 'r_critic', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'тест', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'r_critic', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'r_critic', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'r_critic', by='agent')
        sc.set_fields(self._state(), 'r_critic', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'r_critic', by='agent')
        sc.set_fields(self._state(), 'r_critic', 'critic',
                      {'critic': {'score': 7.0, 'status': 'weak'}},
                      by='model')

        report = sc.report_md(self._state())
        self.assertIn('образец', report)
        self.assertIn('идея', report)
        self.assertIn('основа', report)
        self.assertIn('сборка', report)
        self.assertIn('критик', report)
        self.assertIn('одобрено', report)
        self.assertIn('размножение', report)
        # Заголовок таблицы
        self.assertIn('Карточка', report)
        self.assertIn('Направление', report)
        self.assertIn('Этап', report)
        self.assertIn('Идея', report)
        self.assertIn('Балл критика', report)
        self.assertIn('Чего не хватает', report)
        self.assertIn('Что дальше', report)

    def test_report_md_for_card_with_critic(self):
        sc.new_card(self._state(), 'rc', ref_image='img.jpg')
        sc.advance(self._state(), 'rc', by='agent')
        sc.set_fields(self._state(), 'rc', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'тест', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'rc', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'rc', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'rc', by='agent')
        sc.set_fields(self._state(), 'rc', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'rc', by='agent')
        sc.set_fields(self._state(), 'rc', 'critic',
                      {'critic': {'score': 7.5, 'status': 'weak'}},
                      by='model')
        report = sc.report_md(self._state())
        self.assertIn('7.5', report)

    def test_report_md_shows_missing(self):
        sc.new_card(self._state(), 'r3', ref_image='')
        report = sc.report_md(self._state())
        self.assertIn('ref_image', report)

    def test_report_md_empty_board(self):
        report = sc.report_md(self._state())
        self.assertIn('Карточка', report)


class TestAtomicWrite(unittest.TestCase):
    """Атомарная запись не оставляет повреждённых файлов."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_atomic_write_creates_valid_json(self):
        sc.new_card(self._state(), 'atomic', ref_image='img.jpg')
        path = sc._card_dir(self._state()) / 'atomic.json'
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(data['id'], 'atomic')

    def test_partial_write_does_not_corrupt(self):
        """Проверка атомарности: временный файл + замена."""
        sc.new_card(self._state(), 'crash', ref_image='img.jpg')
        path = sc._card_dir(self._state()) / 'crash.json'
        sc.save(self._state(), sc.load(self._state(), 'crash'))
        self.assertTrue(path.exists())
        json.loads(path.read_text(encoding='utf-8'))


class TestFullCycle(unittest.TestCase):
    """Полный цикл от new до variations с no_photo."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='sc_test_'))
        self.root = self.tmp / 'root'
        self.root.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _state(self):
        return self.root

    def test_full_cycle_no_photo(self):
        """no_photo пропускает основу."""
        sc.new_card(self._state(), 'np', ref_image='img.jpg', no_photo=True)

        # ref → idea
        card = sc.advance(self._state(), 'np', by='agent')
        self.assertEqual(card['stage'], 'idea')

        # Заполняем idea
        sc.set_fields(self._state(), 'np', 'idea',
                      {'direction': 'SP',
                       'pattern': 'specific_number',
                       'idea': 'Конкретная цифра мотивирует действовать',
                       'chain': _chain()},
                      by='agent')
        # idea → render (пропуская base)
        card = sc.advance(self._state(), 'np', by='max',
                          evidence='Max одобрил идею для текстового креатива')
        self.assertEqual(card['stage'], 'render')

        # render → critic
        sc.set_fields(self._state(), 'np', 'render',
                      {'image': 'renders/np.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        card = sc.advance(self._state(), 'np', by='agent')
        self.assertEqual(card['stage'], 'critic')

        # critic → approved
        sc.set_fields(self._state(), 'np', 'critic',
                      {'critic': {'score': 8.0, 'status': 'pass'}},
                      by='critic_model')
        card = sc.advance(self._state(), 'np', by='max',
                          evidence='Max одобрил этот вариант для размножения')
        self.assertEqual(card['stage'], 'approved')

        # approved → variations
        card = sc.advance(self._state(), 'np', by='max',
                          evidence='Max подтвердил запуск всех вариаций этой карточки')
        self.assertEqual(card['stage'], 'variations')

    def test_full_cycle_with_photo(self):
        """Полный цикл с фото."""
        sc.new_card(self._state(), 'fp', ref_image='img.jpg')
        sc.advance(self._state(), 'fp', by='agent')
        sc.set_fields(self._state(), 'fp', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'Идея', 'chain': _chain()},
                      by='agent')
        sc.advance(self._state(), 'fp', by='max', evidence='X' * 20)
        sc.set_fields(self._state(), 'fp', 'base',
                      {'base_prompt': 'p', 'base_image': 'i.png'},
                      by='agent')
        sc.advance(self._state(), 'fp', by='agent')
        sc.set_fields(self._state(), 'fp', 'render',
                      {'image': 'i.png',
                       'lines': {'headline': 'H', 'sub': 'S', 'cta': 'C'}},
                      by='agent')
        sc.advance(self._state(), 'fp', by='agent')
        sc.set_fields(self._state(), 'fp', 'critic',
                      {'critic': {'score': 9.0, 'status': 'pass'}},
                      by='model')
        sc.advance(self._state(), 'fp', by='max', evidence='X' * 20)
        sc.advance(self._state(), 'fp', by='max', evidence='X' * 20)
        card = sc.load(self._state(), 'fp')
        self.assertEqual(card['stage'], 'variations')

    def test_advance_without_evidence_on_gate_fails(self):
        """advance без evidence на воротах Max падает."""
        sc.new_card(self._state(), 'gate', ref_image='img.jpg')
        sc.advance(self._state(), 'gate', by='agent')
        sc.set_fields(self._state(), 'gate', 'idea',
                      {'direction': 'SP', 'pattern': 'specific_number',
                       'idea': 'idea', 'chain': _chain()},
                      by='agent')
        # Пытаемся перейти idea→base без evidence
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'gate', by='max', evidence='')
        with self.assertRaises(ValueError):
            sc.advance(self._state(), 'gate', by='max', evidence='коротко')

    def test_back_without_note_fails(self):
        """back без note падает."""
        sc.new_card(self._state(), 'bn', ref_image='img.jpg')
        sc.advance(self._state(), 'bn', by='agent')
        with self.assertRaises(ValueError):
            sc.back(self._state(), 'bn', 'ref', by='max', note='')

    def test_unknown_field_raises(self):
        """Неизвестное поле падает."""
        sc.new_card(self._state(), 'uf', ref_image='img.jpg')
        with self.assertRaises(ValueError):
            sc.set_fields(self._state(), 'uf', 'ref', {'nonexistent': 'x'}, by='agent')

    def test_report_md_russian_stage_names(self):
        """report_md на русском содержит этап."""
        sc.new_card(self._state(), 'rus', ref_image='img.jpg')
        report = sc.report_md(self._state())
        self.assertIn('образец', report)
        self.assertIn('|', report)


class TestRegister(unittest.TestCase):
    """Проверка регистрации CLI подкоманд."""

    def test_register_all_subcommands(self):
        import argparse
        parser = argparse.ArgumentParser()
        actions = parser.add_subparsers(dest='cmd')
        sc.register(actions)
        for cmd in ['card-new', 'card-set', 'card-advance', 'card-back', 'card-show', 'card-board']:
            args = [cmd]
            if cmd == 'card-new':
                args += ['my_id', '--ref-image', 'x.jpg']
            elif cmd == 'card-set':
                args += ['my_id', '--stage', 'ref', '--file', 'x.json', '--by', 'agent']
            elif cmd == 'card-advance':
                args += ['my_id', '--by', 'max', '--evidence', 'test']
            elif cmd == 'card-back':
                args += ['my_id', '--stage', 'ref', '--note', 'reason', '--by', 'max']
            elif cmd == 'card-show':
                args += ['my_id']
            elif cmd == 'card-board':
                pass
            a = parser.parse_args(args)
            self.assertTrue(callable(a.fn), f'{cmd}: fn не функция')


if __name__ == '__main__':
    unittest.main()