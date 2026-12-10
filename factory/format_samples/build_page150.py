# -*- coding: utf-8 -*-
"""Страница: 25 образцов, у каждого образец слева и 6 вариаций справа. Метки только из принятых списков."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import html, json, re, shutil, sys
from pathlib import Path
H = Path(__file__).resolve().parent
sys.path.insert(0, str(FS_ROOT.parent / 'vendor'))
from PIL import Image
S = Path(str(FS_ROOT))
labels = json.loads(Path(str(FS_ROOT.parent / 'presets/labels_standard.json')).read_text(encoding='utf-8'))
refs = json.load(open(S / 'refs20.json', encoding='utf-8'))
log = json.load(open(H / 'out/log.json', encoding='utf-8'))
old = json.load(open(S / 'tpl_items.json', encoding='utf-8'))
PUB = S / 'fmt_pub3'
if PUB.exists():
    shutil.rmtree(PUB)
(PUB / 'img').mkdir(parents=True)
HA = dict(SP='SP.a7', SC='SC.a8', LK='LK.a1', DB='DB.a4', FS='FS.a2', ID='ID.a4')
items = {}
for x in old:
    items.setdefault(x['c'], []).append((x['d'], x['a'], x['f']))
items['hollow'] = [(d, HA[d], str(H.parent / 'templates')) for d in HA]
for x in log:
    items.setdefault(x['c'], []).append((x['d'], x['a'], x['f']))
F = labels['formats']
# образец: бренд, фраза образца, формат Runneth, метка Формат, что оставили, что заменили
INFO = [
 ('cat', 'Fiverr', 'Me, looking at my competitors launching way ahead of me…', 'Meme', 'F19', 'Строка «Me, ...» на белом и фото кота снизу. Кот один на все варианты.', 'Ситуация про нашу боль, призыв последней строкой.', S / 'rn_ref/full_FC02.png'),
 ('billo', 'Billo', 'Let’s hire a creator our audience won’t relate to. - said no one ever.', 'Meme', 'F19', 'Заголовок с засечками, «said no one ever», коллаж лиц, наклонная плашка.', 'Абсурд про данные, на коллаже взрослые люди.', S / 'rn_ref/full_FC03.png'),
 ('ollie', 'Ollie', 'OFFICIAL APOLOGY STATEMENT', 'Letter', 'F17', 'Заголовок, линия, абзацы, список, подпись и логотип.', 'Извиняемся перед теми, кто торгует данными.', S / 'rn_ref/full_FC04.png'),
 ('bb', 'ARMRA', 'HAVE YOU POOPED YET?', 'Billboard', 'F27', 'Щит снизу на фоне неба, вопрос в две строки, лаймовые буквы.', 'Вопрос про данные. Щит один на все варианты.', S / 'rn_ref/armra_wild.png'),
 ('hollow', 'Hollow Alpaca Socks', 'STOP BUYING NYLON COMPRESSION SOCKS…', 'Pattern Interrupt', 'F17', 'STOP и привычка слева, предмет в разрезе справа, значок, плашка.', 'Свой предмет с начинкой на каждое направление.', S / 'rn_ref/full_FC11.png'),
 ('manual', 'Manual', '1 in 5 men don’t realise they’re losing hair', 'Statistic', 'F17', 'Крупная доля, строка, ряд человечков, одна кнопка.', 'Вместо волос наша боль. Цифры нет: без слова Max пока «Many people».', None),
 ('fyxer', 'Fyxer', 'Things Fyxer saved me from:', 'Notes App', 'F13', 'Экран заметок: заголовок и короткий список со значками.', 'Список про нашу боль, призыв строкой внизу.', None),
 ('ourplace', 'Our Place', 'Our Spring Sale is happening right now… That’s it.', 'Notes App', 'F13', 'Огромный текст в заметке, «That’s it.», логотип внизу.', 'Вместо распродажи то, что происходит сейчас с данными.', None),
 ('patel', 'Neil Patel', 'LAST CHANCE BEFORE PRICES GO UP FOR 2026!', 'Sign', 'F27', 'Обычный человек смотрит в камеру и держит лист с фразой маркером.', 'Человек свой, на листе наша боль.', None),
 ('butcher', 'ButcherBox', 'GROUND BEEF FREE FOR LIFE', 'Sign', 'F27', 'Лист от руки на деревянном столе: контурная строка, жирная строка, список.', 'Вопрос про данные вместо оффера на мясо.', None),
 ('hoot', 'Hootsuite', 'The risk is what you don’t see', 'Pattern Interrupt', 'F28', 'Серый фон, красный знак, короткая фраза, карточка продукта, кнопка. Размер 1200×628.', 'Карточка продукта наша: первый экран квиза.', None),
 ('rocket', 'Rocket Money', 'Look mom! My bills organized themselves', 'Meme', 'F19', 'Кот в космосе с телефоном и белая фраза с обводкой. Размер как у образца.', 'На экране наш квиз, фраза про нашу боль.', None),
 ('superside', 'Superside', 'competitor is crushing their new campaign…', 'Text Message', 'F15', 'Тёмная переписка на весь кадр: вопрос, ответ, совет, «посмотрю завтра».', 'Разговор про нашу боль, совет ведёт на проверку.', None),
 ('seed', 'Seed', 'Is your probiotic actually effective?', 'Us Vs Them', 'F16', 'Две половины, карточка с вопросом сверху, подписи, предмет на каждой половине.', 'Вместо банок телефоны, сравниваем способы.', None),
 ('fiverr2', 'Fiverr', 'Where your time goes', 'Before and After', 'F16', 'Без и с: столбик цветных плашек против одной большой зелёной.', 'Куда уходит время из-за нашей боли.', None),
 ('prose', 'Prose', 'Our official apology to hairstylists everywhere.', 'Letter', 'F17', 'Письмо на шалфейном фоне, логотип, выделенная фраза, кнопка-капсула.', 'Извиняемся перед мошенниками и продавцами данных.', None),
 ('calm', 'Calm', 'I’m begging you, stop asking', 'Letter', 'F17', 'Ночное небо, фраза, вопросы в кавычках, объяснение, подчёркнутый призыв, предмет внизу.', 'Вопросы человека с нашей болью, вместо будильника телефон.', None),
 ('bark', 'BarkBox', 'LIMITED STOCK! FREE OLLIE BED!', 'Whiteboard', 'F23', 'Доска маркерами в комнате, галочки, собака рядом.', 'На доске наша боль, рядом собака со старым телефоном.', None),
 ('mammoth', 'Happy Mammoth', 'LAST CHANCE! Hurry before it’s gone!', 'Post It', 'F27', 'Мрамор, растение, продукт и жёлтый стикер от руки.', 'Продукт: телефон с нашим квизом.', None),
 ('noom', 'Noom', 'Tap your goal weight', 'Post It', 'F32', 'Рука держит оранжевый стикер с кружками, красная полоса с заголовком.', 'Кружки про нашу боль: человек сам находит себя.', None),
 ('headspace', 'Headspace', 'This is your sign to slow down', 'Billboard', 'F27', 'Уличная стойка на тротуаре, синий постер, фраза «This is your sign…», солнце.', 'Что именно пора сделать с данными.', None),
 ('hers', 'Hers', 'Don’t overpay for Ozempic in Canada.', 'Billboard', 'F27', 'Постер на остановке: логотип, короткая фраза, крупный оффер, продукт под углом.', 'Продукт: телефон с нашим квизом.', None),
 ('pixel', 'Google Cloud', 'Are you the next programming prodigy?', 'Nostalgia', 'F17', 'Пиксельный космос, розовый вопрос, абзац, розовая кнопка.', 'Вопрос «Are you the next…» про нашу боль.', None),
 ('primal', 'Primal Queen', 'POV: Me in my GLP-1 after taking Primal Queen…', 'Meme', 'F19', 'Персиковый фон, смешной рисунок линией, цветная строка POV.', 'Человек выбрасывает телефон, строка про нашу боль.', None),
 ('armra2', 'ARMRA', 'Search History…', 'Native Search', 'F24', 'Светлый фон, логотип, окно истории поиска, блок с кнопкой и продуктом.', 'История поиска человека с нашей болью.', None),
]
e = lambda s: html.escape(str(s), quote=True)
files, secs, n = {}, [], 0
def save(src, name):
    a = Image.open(src).convert('RGB')
    a.save(PUB / 'img' / name, quality=86)
    files['img/' + name] = 'img/' + name
    return a.size
for key, brand, text, rn, code, kept, changed, ref in INFO:
    ref = ref or (S / 'rn_ref20' / f'{key}.png')
    save(ref, f'{key}_ref.jpg')
    cards = []
    assert len(items[key]) == 6, (key, len(items[key]))
    for d, a, f in items[key]:
        src = S / 'fmt_pub2/img' / f'hollow_{d}.jpg' if key == 'hollow' else f
        name = f'{key}_{d}.jpg'
        w, h = save(src, name)
        assert labels['angles'][a]['direction'] == d
        n += 1
        cards.append(f'<figure data-d="{d}"><a href="img/{name}" target="_blank"><img src="img/{name}" alt="{e(labels["directions"][d])}" loading="lazy" width="{w}" height="{h}"></a><figcaption><b>{e(labels["directions"][d])}</b> · {e(labels["angles"][a]["name"])}</figcaption></figure>')
    secs.append(f'<section data-c="{key}"><div class="src"><p class="eyebrow">Образец из Runneth</p><img src="img/{key}_ref.jpg" alt="Образец {e(brand)}" loading="lazy"><h2>{e(brand)}</h2><p class="orig">{e(text)}</p><dl><dt>Формат Runneth</dt><dd>{e(rn)}</dd><dt>Метка у нас</dt><dd>Формат: {e(F[code])}</dd><dt>Оставили</dt><dd>{e(kept)}</dd><dt>Заменили</dt><dd>{e(changed)}</dd></dl></div><div class="grid">{"".join(cards)}</div></section>')
chips = ''.join(f'<button type="button" aria-pressed="false" data-d="{k}">{e(v)}</button>' for k, v in labels['directions'].items() if k != 'BR')
pg = (S / 'statika-ot-formata.html').read_text(encoding='utf-8')
style = re.search(r'<style>.*?</style>', pg, re.S)[0]
script = re.search(r'<script>.*?</script>', pg, re.S)[0]
new = f'''<title>Статика от формата</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&display=swap">
{style}
<main><header><h1>Статика от формата</h1><p>{len(INFO)} образцов Runneth, в каждом 6 вариаций: {n} картинок. Размер кадра как у образца, основа одна на образец, буквы поставлены точно. В рекламу ничего не ушло. Тексты черновые.</p><div class="chips" id="chips"><button type="button" aria-pressed="true" data-d="">Все направления</button>{chips}</div></header>
{"".join(secs)}
</main>
{script}'''
(S / 'statika-ot-formata.html').write_text(new, encoding='utf-8')
json.dump(files, open(S / 'fmt3_files.json', 'w'))
print(n, len(files), len(INFO))
