# -*- coding: utf-8 -*-
"""Добавляет на страницу вторые 25 образцов: всего 50 образцов и 300 картинок. Старые файлы страницы не трогает."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import html, json, re, sys
from pathlib import Path
H = Path(__file__).resolve().parent
sys.path.insert(0, str(FS_ROOT.parent / 'vendor'))
from PIL import Image
S = Path(str(FS_ROOT))
labels = json.loads(Path(str(FS_ROOT.parent / 'presets/labels_standard.json')).read_text(encoding='utf-8'))
refs = json.load(open(S / 'refs25b.json', encoding='utf-8'))
log = json.load(open(H / 'out/log2.json', encoding='utf-8'))
PUB = S / 'fmt_pub4'
(PUB / 'img').mkdir(parents=True, exist_ok=True)
F = labels['formats']
INFO = [
 ('mind', 'What does a cognitive boost actually feel like?', 'Infographic', 'F20', 'Вопрос и два графика рядом: как есть и как лучше.', 'Графики про чувство, а не про результат: цифр и обещаний нет.'),
 ('ag1list', 'Looking for “the one”? We’ve got you.', 'Listicle', 'F20', 'Заголовок с кавычками, список-строки, кнопка, рука с продуктом.', 'В руке телефон с нашим квизом.'),
 ('ag1week', 'Support your energy levels with just 1 scoop per day', 'How To', 'F20', 'Лента дней недели, среда увеличена.', 'Вместо ложки телефон: звонок приходит по расписанию.'),
 ('ryze', 'Lost My Waistline. Last seen 3 weeks ago', 'Countdown', 'F17', 'Рамка из цветов, надпись «Lost My…», «Last seen…», строки справа.', 'Что потерял человек с нашей болью.'),
 ('upwork', 'Your competitor just hired their AI expert.', 'Case Study', 'F17', 'Зелёный фон, крупная фраза, карточка профиля, логотип.', 'Вместо профиля карточка: что о вас может быть на чужом листе.'),
 ('vista', 'Reminder. Decline / Accept', 'UI Mockup', 'F14', 'Окно телефона с напоминанием на тёмном снимке, предмет в центре.', 'Предмет: старый жёлтый телефон.'),
 ('clickup', 'Hire an AI marketer for your team?', 'UI Mockup', 'F17', 'Тёмный фон, звезда, вопрос, большой переключатель.', 'Вопрос про нашу боль.'),
 ('qure', '5 Reasons Why Thousands Are Switching…', 'Document Mockup', 'F24', 'Выглядит как статья: выделенные слова, строка данных, снимок из двух половин.', 'Без цифр и «тысяч»: источника нет.'),
 ('hum', '“Is my metabolism slowing down in my 30s?”', 'Quiz', 'F32', 'Карточка «frequently asked question» и кнопка «find out» на снимке.', 'Вопросы человека с нашей болью.'),
 ('burga', 'Yes, it’s pricey.', 'Split Screen', 'F17', 'Крупный предмет под углом, короткое признание, объяснение капсом.', 'Признание про нашу боль, вместо чехла телефон в таком же чехле.'),
 ('hawke', 'Are you showing up in AI chatbot conversations?', 'Native Search', 'F24', 'Красный фон, вопрос, строка поиска, ответ, ястреб снизу.', 'Запросы человека с нашей болью.'),
 ('sans', 'PET OWNERS LOVE SANS', 'Cartoon', 'F21', 'Ретро-мультик, крупная шапка, жёлтый фон.', 'Герой — телефон, который гонит воришек.'),
 ('byredo', 'без заголовка, надписи маркером на стене', 'Unconventional Text Placement', 'F27', 'Зелёные надписи маркером на белом, предметы сверху.', 'Вместо флаконов телефоны, надпись про нашу боль.'),
 ('liven', 'I KNOW YOU LOVE ME. I’m Just Not Always Sure…', 'Nostalgia', 'F17', 'Радуга-арка, цветы, сетка, короткое письмо от лица предмета.', 'Письмо от лица мошенника или старого пароля. Призыв вместо «Take a quiz».'),
 ('onnit', 'Daytime / Nighttime Package', 'Venn Diagram', 'F23', 'Два круга маркером на доске, рука с продуктом в пересечении.', 'Круги про нашу боль, в руке телефон.'),
 ('flow', 'Is this your boob shape?', 'Flowchart', 'F20', 'Схема вопросов со стрелками Yes / No, кнопка в конце.', 'Те же шаги, как в начале нашего квиза.'),
 ('grove', 'NEWS FLASH. Moms are trashing their plastic cutting boards…', 'News', 'F30', 'Потёртый предмет в руке, красная плашка, новость снизу.', 'Вместо доски исцарапанный телефон. Новость без цифр.'),
 ('rheal', '“THAT’S NORMAL FOR YOUR AGE.”', 'Handwritten', 'F17', 'Реплика в рисованном облачке, записки от руки, «our designer is on leave».', 'Про возраст писать нельзя, поэтому «THESE DAYS». На листе наш квиз.'),
 ('loop', 'SUSPECT: Full Coverage Bundle. REWARD: 20% off', 'Flyer', 'F27', 'Листовка на дверях лифта, скотч, «Suspect» и «Reward».', 'Подозреваемые: старые формы и утечки. Награда: бесплатная проверка.'),
 ('stone', 'NO STEVIA ELECTROLYTES, FOR FREE.', 'Unexpected Text Placement', 'F27', 'Трафарет на мокрых плитах, логотип и короткие строки.', 'Текст про нашу боль.'),
 ('atlas', 'Did you take some of my Atlas Coffee when you left?', 'Text Message', 'F15', 'Смешная переписка на белом, чёрная плашка в конце.', 'Разговор про звонок, ссылку, пароль.'),
 ('orgain', '2025 fitness goal: Skipping protein / Orgain’s shakes', 'Toggle', 'F26', 'Селфи в зеркале и окно с двумя переключателями.', 'Переключатели: плохая привычка выключена, полезная включена.'),
 ('bonobos', '$79 Weekday Warrior Dress Pants', 'Offer-First Banner', 'F17', 'Оффер крупно слева, человек справа, круглая плашка, бренд снизу.', 'Вместо цены «FREE Email Check», это единственный наш оффер.'),
 ('motion', 'Bet you can’t score above a 7', 'Quiz', 'F32', 'Рука с телефоном, косая наклейка-вызов, на экране квиз.', 'Вызов без цифры, на экране наша карточка.'),
 ('function', 'Your body is full of signals. Learn to read them.', 'Case Study', 'F12', 'Тёплый фон, стеклянные карточки, короткая строка про продукт.', 'Сигналы про телефон и почту, в карточке наш квиз.'),
]
e = lambda s: html.escape(str(s), quote=True)
files, secs, n = {}, [], 0
def save(src, name):
    a = Image.open(src).convert('RGB')
    a.save(PUB / 'img' / name, quality=86)
    files['img/' + name] = 'img/' + name
    return a.size
for key, text, rn, code, kept, changed in INFO:
    brand = refs[key]['brand']
    page = 'https://runneth.com/alysha/visual-formats' if refs[key]['fmt'].startswith('al:') else 'https://runneth.com/library/formats/' + refs[key]['fmt'].split(':')[1]
    save(S / 'rn_ref30' / f'{key}.png', f'{key}_ref.jpg')
    cards = []
    rows = [x for x in log if x['c'] == key]
    assert len(rows) == 6, (key, len(rows))
    for x in rows:
        d, a = x['d'], x['a']
        assert labels['angles'][a]['direction'] == d
        name = f'{key}_{d}.jpg'
        w, h = save(x['f'], name)
        n += 1
        cards.append(f'<figure data-d="{d}"><a href="img/{name}" target="_blank"><img src="img/{name}" alt="{e(labels["directions"][d])}" loading="lazy" width="{w}" height="{h}"></a><figcaption><b>{e(labels["directions"][d])}</b> · {e(labels["angles"][a]["name"])}</figcaption></figure>')
    secs.append(f'<section data-c="{key}"><div class="src"><p class="eyebrow">Образец из Runneth</p><img src="img/{key}_ref.jpg" alt="Образец {e(brand)}" loading="lazy"><h2>{e(brand)}</h2><p class="orig">{e(text)}</p><dl><dt>Формат Runneth</dt><dd><a href="{e(page)}">{e(rn)}</a></dd><dt>Метка у нас</dt><dd>Формат: {e(F[code])}</dd><dt>Оставили</dt><dd>{e(kept)}</dd><dt>Заменили</dt><dd>{e(changed)}</dd></dl></div><div class="grid">{"".join(cards)}</div></section>')
f = H / 'statika-150.html'
if not f.exists():
    f.write_text((S / 'statika-ot-formata.html').read_text(encoding='utf-8'), encoding='utf-8')
pg = f.read_text(encoding='utf-8')
pg = re.sub(r'\d+ образцов Runneth, в каждом 6 вариаций: \d+ картинок\.', f'50 образцов Runneth, в каждом 6 вариаций: {150 + n} картинок.', pg)
assert '</main>' in pg
pg = pg.replace('</main>', ''.join(secs) + '</main>', 1)
(S / 'statika-ot-formata.html').write_text(pg, encoding='utf-8')
json.dump(files, open(S / 'fmt4_files.json', 'w'))
print(n, len(files), pg.count('<section data-c='), pg.count('<figure data-d='))
print(json.dumps(files, separators=(',', ':')))
