"""Max 08.10.2026: the explore card in Telegram is plain Russian (card_human.telegram), no internal codes."""
import re
import unittest

from card_human import telegram


class CardHuman(unittest.TestCase):
    CARD = dict(order='STU-20261008-001', elements=[
        dict(id='AIF_1', profile='object_phone', persona=None, scene='S30', style='dark_dramatic', effective_render='dark_dramatic',
             ratio='1:1', text=[('hook', 'F*CK SPAM CALLS'), ('cta', 'Check your email free')]),
        dict(id='AIF_2', profile='drawn_peer', persona='grandma_74', scene='S04', style='flat_illustration',
             effective_render='archetype:stylized', ratio='4:5', text=[('hook', 'HOW TO GET RID OF SPAM CALLS')])],
        sample=dict(items=['AIF_1']), pack=dict(images=1))
    PRESETS = dict(visual_profiles=[dict(id='object_phone', label_ru='Телефон без людей'), dict(id='drawn_peer', label_ru='Рисованный герой')],
                   scenes={'S30': dict(label='Тумбочка ночью'), 'S04': dict(label='Phone book and tablet')})

    def test_plain_russian_without_internal_codes(self):
        text = telegram(self.CARD, self.PRESETS, 'spam_calls')
        for code in ('object_phone', 'drawn_peer', 'grandma_74', 'S30', 'S04', 'dark_dramatic', 'flat_illustration', 'archetype', 'brand'):
            self.assertNotIn(code, text)
        self.assertIn('Тема: спам-звонки', text)
        self.assertIn('бабушка ~74 лет, телефонный справочник и планшет', text)
        self.assertIn('Надпись: «F*CK SPAM CALLS»', text)
        self.assertIn('0 ₽', text)
        self.assertIn('ответь «утверждаю»', text)
        self.assertIn('← в образце', text.splitlines()[5])
        self.assertNotIn('без людей: без людей', text)

    def test_hermes_manual_requires_verbatim_telegram_card(self):
        from pathlib import Path
        manual = (Path(__file__).resolve().parents[1]/'HERMES.md').read_text(encoding='utf-8')
        self.assertIn('studio card --order <id> --telegram', manual)
        self.assertRegex(manual, r'Никаких внутренних кодов')


if __name__ == '__main__':
    unittest.main()
