"""Третий круг: щит и табличка починены, запрещённое слово заменено, страница только с тем, что выдержало сверку."""
import pathlib as _p
FS_ROOT = _p.Path(__file__).resolve().parent
import html, json, re, sys
from pathlib import Path
S = Path(str(FS_ROOT))
src = (S / 'tpl_round2.py').read_text(encoding='utf-8')
src = src.replace('stay online forever', 'stay online for years').replace('stay on their lists forever', 'stay on their lists for years').replace('keep working forever', 'keep working for years')
src = src.replace("font:400 190px/206px Anton,Impact,sans-serif;letter-spacing:1px;white-space:nowrap", "font:400 190px/1.12 Anton,Impact,sans-serif;letter-spacing:1px;white-space:nowrap;align-items:flex-start")
src = src.replace('while(d.offsetWidth>880&&s>80)', 'while(d.offsetWidth>900&&s>80)').replace('let s=190;', 'let s=230;')
src = src.replace("'left:330px;top:250px;width:860px'", "'left:400px;top:250px;width:800px'").replace("left:44px;top:440px;width:530px}'", "left:44px;top:440px;width:560px}'")
src = src.replace("font:700 84px/90px')", "font:700 80px/86px').replace('font:500 38px/42px', 'font:500 34px/38px')")
src = src.replace("'NEW NUMBERS KEEP CALLING. SITES MAY KEEP SELLING YOURS.', ('30 DAY'", "'NEW NUMBERS KEEP CALLING.', ('30 DAY'")
src = src.replace("'At PersProtect, we set out to get people's", "'At PersProtect, we set out to get people’s").replace('"At PersProtect, we set out to get people\'s', '"At PersProtect, we set out to get people’s')
exec(compile(src, 'round2', 'exec'))

items = json.load(open(S / 'tpl_items.json', encoding='utf-8'))
labels = json.loads(Path(str(FS_ROOT.parent / 'presets/labels_standard.json')).read_text(encoding='utf-8'))
PUB = S / 'fmt_pub2'
(PUB / 'img').mkdir(parents=True, exist_ok=True)
INFO = [
 ('cat', 'Fiverr', 'Me, looking at my competitors launching way ahead of me because they outsourced while I insisted on doing it myself', 'full_FC02.png', 'Мем', 'Мем', 'https://runneth.com/library/formats/meme', 'Белый верх со строкой «Me, ...» и большое фото кота снизу. Кот один на все варианты.', 'Ситуация про нашу боль. Призыв дописан последней строкой.'),
 ('billo', 'Billo', "Let's hire a creator our audience won't relate to. - said no one ever.", 'full_FC03.png', 'Мем', 'Мем', 'https://runneth.com/library/formats/meme', 'Заголовок с засечками, «- said no one ever.», коллаж лиц, наклонная фиолетовая плашка. Коллаж один на все варианты.', 'Абсурдная фраза про данные. На коллаже взрослые люди, как наша аудитория.'),
 ('ollie', 'Ollie', 'OFFICIAL APOLOGY STATEMENT', 'full_FC04.png', 'Письмо', 'Текст (картинка)', 'https://runneth.com/library/formats/letter', 'Заголовок, линия, абзацы, список, подпись и логотип справа.', 'Извиняемся перед теми, кто торгует данными.'),
 ('bb', 'ARMRA', 'HAVE YOU POOPED YET?', 'armra_wild.png', 'Billboard', 'Текст на предмете', 'https://runneth.com/alysha/visual-formats', 'Щит снизу на фоне неба, один вопрос двумя строками, лаймовые буквы, логотип над щитом.', 'Вопрос про данные. Щит один на все варианты.'),
 ('hollow', 'Hollow Alpaca Socks', 'STOP BUYING NYLON COMPRESSION SOCKS FOR SWOLLEN LEGS.', 'full_FC11.png', 'Pattern Interrupt', 'Текст (картинка)', 'https://runneth.com/library/formats/pattern-interrupt', 'STOP и привычка слева, предмет в разрезе с забавной начинкой справа, значок гарантии, плашка.', 'Телефон в разрезе, внутри звонящие телефончики. Для других направлений нужна своя начинка.'),
]
e = lambda s: html.escape(str(s), quote=True)
files, secs, n = {}, [], 0
for key, brand, text, ref, rn, fm, page, kept, changed in INFO:
    a = T.Image.open(S / 'rn_ref' / ref).convert('RGB')
    a.save(PUB / 'img' / f'{key}_ref.jpg', quality=90)
    files[f'img/{key}_ref.jpg'] = f'img/{key}_ref.jpg'
    cards = []
    for it in [x for x in items if x['c'] == key]:
        T.Image.open(it['f']).convert('RGB').save(PUB / 'img' / f'{it["id"]}.jpg', quality=88)
        files[f'img/{it["id"]}.jpg'] = f'img/{it["id"]}.jpg'
        n += 1
        cards.append(f'<figure data-d="{it["d"]}"><a href="img/{it["id"]}.jpg" target="_blank"><img src="img/{it["id"]}.jpg" alt="{e(labels["directions"][it["d"]])}" loading="lazy" width="1080" height="1920"></a><figcaption><b>{e(labels["directions"][it["d"]])}</b> · {e(labels["angles"][it["a"]]["name"])}</figcaption></figure>')
    secs.append(f'<section data-c="{key}"><div class="src"><p class="eyebrow">Образец из Runneth</p><img src="img/{key}_ref.jpg" alt="Образец {e(brand)}" loading="lazy"><h2>{e(brand)}</h2><p class="orig">{e(text)}</p><dl><dt>Формат Runneth</dt><dd><a href="{e(page)}">{e(rn)}</a></dd><dt>Метка у нас</dt><dd>Формат: {e(fm)}</dd><dt>Оставили</dt><dd>{e(kept)}</dd><dt>Заменили</dt><dd>{e(changed)}</dd></dl></div><div class="grid">{"".join(cards)}</div></section>')
have = {x['d'] for x in items}
chips = ''.join(f'<button type="button" aria-pressed="false" data-d="{k}">{e(v)}</button>' for k, v in labels['directions'].items() if k in have)
pg = (S / 'statika-ot-formata.html').read_text(encoding='utf-8')
style = re.search(r'<style>.*?</style>', pg, re.S)[0]
script = re.search(r'<script>.*?</script>', pg, re.S)[0]
style = style.replace('repeat(auto-fill,minmax(210px,1fr))', 'repeat(auto-fill,minmax(180px,1fr))')
new = f'''<title>Статика от формата</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&display=swap">
{style}
<main><header><h1>Статика от формата</h1><p>Переделано по образцам: размер 1080×1920, как у образца, текст в середине кадра. Основа картинки одна на образец, буквы поставлены точно. {n} картинок, 5 образцов, в рекламу ничего не ушло. Тексты черновые.</p><div class="chips" id="chips"><button type="button" aria-pressed="true" data-d="">Все направления</button>{chips}</div></header>
{"".join(secs)}
</main>
{script}'''
(S / 'statika-ot-formata.html').write_text(new, encoding='utf-8')
json.dump(files, open(S / 'fmt2_files.json', 'w'))
print(n, len(files), json.dumps(files))
