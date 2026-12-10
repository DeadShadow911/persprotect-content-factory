# -*- coding: utf-8 -*-
"""Экраны устройств: вид настоящего телефона и вклейка без каймы. Браузер и сеть не нужны."""
import sys
import unittest
from pathlib import Path

FACTORY = Path(__file__).resolve().parents[1]
for p in (FACTORY, FACTORY / 'vendor'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from PIL import Image, ImageDraw  # noqa: E402
from format_samples import device_ui as D  # noqa: E402


class Screens(unittest.TestCase):
    def test_every_screen_has_real_parts(self):
        call = D.call_screen('Spam Risk')
        for part in ('9:41', 'Spam Risk', 'Decline', 'Accept', 'Remind Me', 'Message', 'mobile'):
            self.assertIn(part, call)
        lock = D.lock_screen([('phone', 'Missed Call', 'Spam Risk')])
        for part in ('9:41', 'Tuesday', 'Missed Call', 'now'):
            self.assertIn(part, lock)
        self.assertIn('Text Message', D.sms_screen('+1 (305) 555-0126', 'Package on hold.'))
        self.assertIn('Inbox', D.mail_screen('Subject', 'Security Alert', ['Line']))
        self.assertIn('Yes, it was me', D.browser_screen('Title', 'Line'))

    def test_font_family_does_not_break_style_attribute(self):
        self.assertNotIn('"', D.UI)


class Tilt(unittest.TestCase):
    """Интерфейс стоит ровно по корпусу: вырез камеры и пальцы не наклоняют экран (жалобы Max 03.11 и 04.11)."""

    def frame(self, angle, finger=False, wide_notch=False):
        S = 4
        W, H = 1080 * S // 2, 1350 * S // 2
        mask = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(mask)
        x0, y0, x1, y1 = 700, 500, 1460, 2200
        d.rounded_rectangle((x0, y0, x1, y1), radius=110, fill=255)
        nw = 300 if wide_notch else 190
        cx = (x0 + x1) // 2
        d.rounded_rectangle((cx - nw, y0 - 20, cx + nw, y0 + 70), radius=28, fill=0)
        if finger:
            d.ellipse((x1 - 90, 1500, x1 + 300, 1760), fill=0)
            d.ellipse((x0 - 300, 1300, x0 + 80, 1480), fill=0)
        mask = mask.rotate(angle, resample=Image.BICUBIC, center=(W / 2, H / 2)).resize((W // S, H // S), Image.LANCZOS)
        frame = Image.new('RGB', mask.size, (90, 110, 130))
        frame.paste(D.MAG, (0, 0), mask)
        return frame

    def test_top_edge_follows_the_body(self):
        import math
        for angle in (0, 3, -3, 6, -6, 11):
            for finger in (False, True):
                for wide in (False, True):
                    q, _ = D.quad_of(self.frame(angle, finger, wide))
                    top = math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]))
                    bottom = math.degrees(math.atan2(q[2][1] - q[3][1], q[2][0] - q[3][0]))
                    # картинка повёрнута против часовой на angle, верхний край идёт вверх: угол отрицательный
                    self.assertAlmostEqual(top, -angle, delta=.35, msg=f'{angle} {finger} {wide} {top}')
                    self.assertAlmostEqual(bottom, -angle, delta=.35, msg=f'{angle} {finger} {wide} {bottom}')


class QuizScreen(unittest.TestCase):
    def test_first_quiz_screen_has_question_and_answers(self):
        page = D.quiz_screen('What brings you here today?', [('📵', "The calls just won't stop"), ('🤔', 'Just checking')])
        for part in ('What brings you here today?', 'Just checking', 'PersProtect', '9:41'):
            self.assertIn(part, page)


class Fill(unittest.TestCase):
    def setUp(self):
        self.frame = Image.new('RGB', (300, 500), (120, 120, 120))
        d = ImageDraw.Draw(self.frame)
        d.rounded_rectangle((60, 60, 240, 440), radius=30, fill=D.MAG)
        d.rectangle((120, 60, 180, 76), fill=(0, 0, 0))  # вырез камеры
        d.rectangle((180, 360, 300, 500), fill=(205, 160, 130))  # палец поверх экрана
        self.q = [(60, 60), (240, 60), (240, 440), (60, 440)]
        self.page = Image.new('RGB', (390, 800), (10, 60, 200))

    def result(self):
        return D.fill_image(self.frame, self.page, self.q, glare=False)

    def test_no_magenta_left(self):
        for r, g, b in self.result().getdata():
            self.assertLess(min(r, b) - g, 40)

    def test_screen_is_filled(self):
        r, g, b = self.result().getpixel((100, 250))
        self.assertGreater(b, 150)
        self.assertLess(r, 60)

    def test_rounded_corner_stays(self):
        self.assertEqual(self.result().getpixel((62, 62)), (120, 120, 120))

    def test_notch_and_finger_stay(self):
        out = self.result()
        self.assertLess(sum(out.getpixel((150, 66))), 40)
        r, g, b = out.getpixel((220, 420))
        self.assertGreater(r, 180)
        self.assertLess(b, 150)


if __name__ == '__main__':
    unittest.main()
