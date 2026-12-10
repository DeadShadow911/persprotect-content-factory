# Копия образца по эталону: статика и видео

**С 05.11.2026 сначала [разбор смысла](meaning.md).** `etalon approve`, `etalon render --direction all`, `reference plan`, `matrix draw` и запись партии `matrix plan`, `matrix multiply` требуют `--meaning <карточка>`, одобренную человеком, или `--no-meaning "причина"`. Причина пишется в журнал образца или в партию.

Слово Max 04.11.2026: «как ты делал вчера в копировании такой подход должен быть эталоном». Смотрит и пишет Claude, команда делает механическое и не даёт пропустить шаг. `matrix adapt` и `reference plan` дешёвой моделью эталоном не считаются: Max поставил 2 и 4 из 10.

## Статика: `factory.py etalon`

Код `etalon.py`, работа лежит в `state/etalon/<id>/`.

```powershell
python factory.py etalon new goodrx --image ref.jpg --source "adheart:goodrx.com, 81 балл"
python factory.py etalon show goodrx
python factory.py etalon base goodrx --name SP --file prompt.txt
python factory.py etalon base-batch goodrx --batch-id BS-20261104-50 --reviewer max --evidence "слова Max"
python factory.py gen --batch state/etalon/goodrx/out/BS-20261104-50 --confirm-images 1
python factory.py etalon base-link goodrx --batch BS-20261104-50
python factory.py etalon render goodrx --direction SP
python factory.py etalon compare goodrx --direction SP
python factory.py etalon approve goodrx --by max --evidence "слова Max после сверки"
python factory.py etalon render goodrx --direction all
python factory.py etalon board goodrx
python factory.py etalon status goodrx
python factory.py etalon list
python factory.py etalon trends --limit 12 --min-days 30 --sheet trends.html
python factory.py etalon take <id строки> --as surf_marquee
python factory.py etalon base-cut bee_blur --name SP
python factory.py etalon base-ref series --name SC --ref SP --role style
python factory.py etalon variety goodrx
python factory.py etalon animate goodrx --direction SP --evidence "слова Max" --by max --amount 4 --seconds 15
```

Порядок и что делает человек:

1. **`new`**: копия образца, замер (размер, палитра, блоки текста с местом, цветом и размером, плоские панели, зоны под текст), `guide.png` (образец с рамками, номерами и сеткой) и стартовый `template.html`. Claude смотрит образец и `guide.png` глазами.
2. **Шаблон**: Claude пишет `template.html` под этот образец: HTML размером ровно с образец, слоты `{{hook}}`, `{{sub}}`, `{{cta}}` и любые свои. `data-slot` у каждого текста, `data-w` и `data-h` — предел ширины и высоты, шрифт уменьшается сам, не больше чем на 40 %. `data-small` — служебная мелочь, не считается в читаемости. В тексте `\n` — перенос, `*слово*` — выделение (`em` в CSS). Слот с именем на `_` — служебный, для классов CSS, OCR его не ищет. `<meta name="etalon-ocr" content="skip">` — рукописный шрифт, который OCR не читает, смотрит человек.
3. **Основа, если нужно фото**: `base` запоминает промпт, Claude пишет его сам; места под текст чистые. Подписка рисует 9:16, 4:5, 1:1, 2:3, 3:2, остальное — отказ до отправки. Лишнее обрезает шаблон (`object-fit:cover`).
4. **Тексты**: `copy.json` по направлениям `SP`, `SC`, `LK`, `DB`, `FS`, `ID`, слова из `presets/product_language.json`, связка смысла — [statics.md](statics.md). Предмет на основе говорит о боли этого направления: один фон на все боли не годится (метафора Hims: срезанный и вырванный с корнем одуванчик, леденец с крючком, домик с ценником).
5. **`render`**: собирает в браузере и проверяет: размер как у образца, нет переполнения, тексты не пересекаются, читается на телефоне (от 11 px при ширине 360), контраст от 3:1, политика текста, OCR прочитал слова, нет трёх слов подряд с образца, нет чужих брендов.
6. **`compare`**: рядом с образцом. Числа — подсказка, решают глаза.
7. **`approve`, `render --direction all`, `board`**: шесть направлений только после одобрения одного.

**Настроение основы (с 07.11.2026).** `etalon render --direction <D> --meaning <карточка>` печатает «Внимание (base_mood)», если в промпте основы улыбка, смех, бодрость (smile, cheerful, happy, amused, relaxed…), а текст на картинке про беду (spam, scam, leak, calls…). Так Max поставил 2 из 10 селфи s4: основа «cheerful man… amused expression» под «I blocked number after number». Не запрет, а сигнал: перерисовать основу под момент (`etalon base` с лицом, которое совпадает с текстом). Слова «calm», «peaceful» не считаются — в промптах основ они значат ровное место под текст. Код — `etalon.base_mood_warning`, слова — `meaning.MOOD_RE` / `PAIN_RE`; проверка — `tests/test_etalon_base_mood.py`.

**Экран телефона.** Интерфейс рисует браузер, а не модель, телефон стоит прямо (жалоба Max 03.11). Основа: экран пустой, чистый цвет `#FF00FF`, телефон `straight-on`, или телефон спиной. Промпт с устройством без этих слов `etalon base` отказывает (`device_prompt_findings`). Вставка: `<meta name="panel" content='{"color":"#ff00ff","html":"panel.html","surface":"phone"}'>`, страница `panel.html` рядом с шаблоном; её высота в CSS `var(--panel-h)`, слоты те же. Проверка `panel_straight` в `render`: поворот до 3°, сторона до 5°, сужение до 1,08. Замер настоящих основ 04.11: телефон в руке 9,6° и сужение 1,5, прямой 0–1°. Бумага и вывески могут лежать под углом: `"surface":"sign"` или `"note"`.

**Проверки `render`.** Линтер видит все слоты шаблона и панели, не только hook, sub, cta. На основе нет букв (`base_clean`). Windows читает очень крупные и мелкие слова на разных масштабах: непрочитанное перечитывается на 50, 70, 150, 200 %. Сменил промпт основы: старая картинка сброшена, новая партия рисует заново.

**Смысл важнее шести направлений.** Если формат не связан с болью, направление пропускается честно: в `copy.json` поле `"_skip": {"FS": "причина"}`. `render --direction all` его обходит, прямой запрос отказывает с причиной.

**Один герой на серию.** Самый простой путь: панели на одной картинке (клоун Truecaller: один человек в двух половинах кадра). Иначе `etalon base-ref`: первая основа идёт образом для следующих через общий реестр `refs`. Кот, предмет, мультяшка: `--role style`. Живой человек: `--role identity --reviewer max --evidence "слова"`, только по решению человека.

**Разные между собой.** `etalon variety <id>` считает похожесть всех пар направлений. Текстовый формат даёт близнецов по замыслу (ClarityCheck: чёрный фон), поэтому на партию для теста берём разные образцы, а не шесть направлений одного.

**Свежие образцы.** `etalon trends` берёт живые объявления конкурентов из базы, держащиеся от `--min-days`, и убирает то, что уже копировали (`state/etalon/*/etalon.json`, `state/vcopy/*/plan.json`). `--media video` для роликов, `--sheet` лист с картинками. `etalon take` заводит образец.

**Анимированная статика из копии.** `etalon animate`: готовая статика с зелёными проверками плюс плавный зум (`creative_control/tixu_zoom.py`, решение Max 06.10), текст картинки не меняется, тишина. Без слова Max файл называется `TEST-PROTOTYPE-NOT-AD.mp4`.

**Ловушки промпта основы.** Слова `print`, `show`, `add`, `write`, `type` перед «on the/a» ворота примут за надпись: «framed print» → «framed picture».

Живые копии 04.11.2026: `state/etalon/ck_phone` (Credit Karma, телефон), `mb_explain` (Malwarebytes, рамка из значков), `noom_tap` (выбери цифру), `hims_metaphor`, `nord_notif`, `pg_person`. Свежие конкуренты: `guardio_hands` (189 дней, 125 копий), `cloaked_brain` (183), `bee_blur` (401), `tc_clown` (149), `cc_dare` (107), `surf_marquee` (73), `sync_call` (31). 0 кредитов, одобрял Claude, слова Max пока нет.

Раскладка строк по шаблону (с 09.11.2026): `python factory.py etalon fill ww_alert_x1 --direction ID --meaning b6_factory` — модель
(`anthropic/claude-sonnet-5.5`, около $0,003) раскладывает историю и строки направления карточки смысла по слотам этого шаблона, глядя на то,
как его заполняли раньше (копии с теми же слотами), и пишет строку в `copy.json` (`--dry` — только показать). Логотип и источник остаются пустыми.
Проверки слов на картинке — и здесь, и при каждом `etalon render`: `copy_harm_missing` (не сказано, что пошло не так), `copy_brand_missing`
(PersProtect не назван крупно), `copy_new_words` (слова, которых нет в карточке; подписи формата вроде «Security alert» не считаются), `copy_wordy` (больше 18 слов), `copy_reply_contradiction` (в переписке человек ответил, а крупный текст говорит «не отвечал» — повтор B5, 3 из 10). При раскладке ещё `copy_slot_long` — слот длиннее, чем его когда-либо заполняли в копиях шаблона (не влезет в плашку); на эти замечания завод один раз переспрашивает модель. Все — предупреждения; обещания §19 блокирует render.
С 09.11 раскладку делает Sonnet (около $0,003): если на картинке потерялся вред, PersProtect или слов больше 18, завод один раз
переспрашивает модель с этими замечаниями и берёт вторую попытку, только если она лучше; ответ в переписке (m2) — то, что человек
написал мошеннику, а не конец истории.

Промпт основы по сцене (с 09.11.2026): `python factory.py etalon base-scene ww_alert_x1 --direction ID --meaning b6_factory` — дешёвая модель
(`deepseek/deepseek-v4-flash`, около $0,001) пишет промпт фото под шаблоном из сцены направления (тот самый момент и то же чувство), держит кадр
прежних основ этого шаблона (где человек, где пусто под слова, какой свет) и сохраняет его как основу (`etalon base`: форма кадра и запрет текста
дописываются). Проверки: `base_mood` (улыбка над бедой), `no_text_rule`, `screen_visible` (экран не отвёрнут), `prompt_length`. Дальше — как обычно:
`etalon base-batch` → `gen` (подписка, 0 кредитов) → `etalon base-link`.

### Экран устройства

Экран телефона или ноутбука на основе рисуется чистым цветом, а готовит его только `format_samples/device_ui.py`: `call_screen`, `lock_screen`, `sms_screen`, `mail_screen`, `browser_screen`, `quiz_screen` (первый экран нашего квиза). Вклейка `fill` держит перспективу по углам панели и край по самой форме цвета, поэтому скругления, вырез камеры и палец остаются как на снимке. Самодельные плашки и кружки вместо экрана не использовать (Max 04.11.2026). Проверка: `tests/test_device_ui.py`.

Углы экрана ищутся по внешнему контуру чистого цвета (`kit.quad_of`), поэтому вырез камеры и пальцы не наклоняют интерфейс относительно корпуса. Прежний способ тянул верхний край к вырезу: телефон стоял ровно, а надписи шли под углом до 10°. Отблеск экрана на столе или перилах рядом с телефоном убирается при вклейке. Если рука закрывает весь край бумаги, этот край на снимке не виден: для таких основ вклеивать без поиска углов.

## Видео: `vif.py vcopy`

Код `video_copy.py`, работа в `state/vcopy/<id>/`. Разбор ролика на сцены делает `reference take`. Деньги — обычный маршрут [podcast.md](podcast.md).

```powershell
python factory.py reference take --from-file refs.json --top 1 --max-cost 0.1
python vif.py vcopy new guardio_stop --card e158ae103bd451f1
python vif.py vcopy check guardio_stop
python vif.py vcopy animatic guardio_stop
python vif.py vcopy compare guardio_stop --video state/vcopy/guardio_stop/animatic/final.mp4
python vif.py vcopy brief guardio_stop --dest brief.json
python vif.py vcopy assemble guardio_stop --clips clips.json
python vif.py vcopy status guardio_stop
```

1. **`new`**: `source.json` со сценами и ритмом (длина, смены на 10 секунд, доля говорящего, первая смена) и `sheet.jpg`. Claude смотрит лист.
2. **`plan.json` пишет Claude**: свои реплики, кадр героя, вставки поверх речи (`covers`: картинка и доли длины клипа), плашки, стили образца. Речь не прерывается, меняется картинка. Экраны рисует браузер.
3. **`check`**: кадры и вставки на месте, длина в пределах ±35 % от образца, смен не меньше 60 %, первая реплика — хук, нет четырёх слов подряд из речи образца, нет бренда образца.
4. **`animatic`**: бесплатный черновик с голосом Microsoft: ритм, вставки, плашки. **`compare`**: лист образец и наша на одних и тех же долях длины.
5. **Платные клипы**: `brief` → `podcast plan` → `script-approve` слово Max → `podcast package` → `cost` → `submit --confirm-credits N` по «go».

### Ролик «текст на видео»: без кредитов

Образец ClarityCheck (111 дней, 9 копий): 7 секунд один кадр и абзац, 3 секунды логотип и кнопка. Код `video_text.py`. Кадр рисует подписка (`etalon base`, `base-batch`, `gen`), буквы браузер, зум завода без дрожи, текст стоит на месте.

```powershell
python vif.py vcopy text render --spec spec.json --out state/vcopy/textvid/SP/out
python vif.py vcopy text qa --file state/vcopy/textvid/SP/out/result.json
```

`spec.json`: `id`, `direction`, `size` `[720,1280]`, `fps`, `base`, `focus`, `zoom_percent` 1–8, `main_seconds`, `end_seconds`, `text` до 320 знаков, `text_y`, `font_px`, `end` `{brand, cta}`. Текст и призыв идут через линтер завода, плохой текст не собирается. `qa` читает абзац и призыв с кадров, сверяет длину и размер. У образца отзыв от первого лица: у нас сцена «POV» без выдуманного клиента. Настоящее движение вместо зума стоит кредитов: отдельное «go».
6. **`assemble`**: монтаж настоящих клипов с теми же вставками и плашками, затем `podcast qa`.

**Что ещё умеет Higgsfield (не подключено, котировка проверена 04.11.2026).** `ad_multiplier_v2` (Recreate) пересъёмка ролика 4–30 с под другой продукт одним запросом, 7 кр./с при 720p, по документации нужен план не ниже Pro, у нас Plus, проверится только на отправке. `ad_multiplier` (правка) сохраняет движение и монтаж, меняет людей и предметы, столько же. Своя сборка через Kling дешевле в 3,5 раза и даёт точные реплики и экраны; Recreate — чтобы сравнить, только по «go».
