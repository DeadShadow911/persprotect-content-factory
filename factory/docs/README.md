# Документация контент-завода — оглавление по задачам

Вход для агентов — [../AGENTS.md](../AGENTS.md) (правила и роли). Здесь — «пользователь просит X → что делать и где подробности».
Команды даны из папки `factory/`; из корня проекта то же самое — `python factory/factory.py …`. Точные флаги — [reference/cli.md](reference/cli.md).

## Разделы

**Копия образца по эталону Max** — [etalon.md](etalon.md): статика `factory.py etalon`, трендовый ролик `vif.py vcopy`.

**Видео-подкаст, интервью, ток-шоу, сцена, селфи (урок 12)** — [podcast.md](podcast.md): `vif.py podcast`.

**Пульт в браузере** — [console.md](console.md): `python factory.py console`, локальные заказы, тексты, карточки, генерация и вердикты.

**Агент Creative Producer** — [cp.md](cp.md): библиотека, ставки недели, квота ChatGPT,
vision-критик, галерея и исходы. Новый герой/черновик хука добавляются командами.

**Любой заказ креатива из чата (с 05.10.2026) — [Студия](studio.md):** `studio new` → раунды вопросов с вариантами, которые считает завод
(данные рекламы, досье, банк хуков, исполнимость) → карточка, сверенная с планом исполнителя → образец → оценка → пак. Что работает в
рекламе — [learn.md](learn.md); досье — [dossier.md](dossier.md). [Creative Control](creative-control.md) — офлайн-форма брифа и исполнитель зума
`tixu_zoom.py`; в чате вместо неё — студия.

| Раздел | О чём |
|---|---|
| «Сделай статику по боли в разных форматах» | [statics.md](statics.md): matrix refs → plan → gen |
| «Сделай до и после про брокеров» | [statics.md](statics.md): comparison interview/plan → review → образец → render/qa → blind → verdict/export; Studio подключается отдельно |
| [broll.md](broll.md) | B-roll-директор 10B: интервью, план A–L, модельные компиляторы, референсы, запрос, QA и фон wall-text |
| [format-catalog.md](format-catalog.md) | **каталог форматов**: просьба своими словами → формат, команды, деньги, что нужно от Max |
| [studio.md](studio.md) | **единый чат-маршрут**: вопросы по группам, карточка со сверкой, согласия (карточка → образец → пак), Tixu-зум, видео |
| [learn.md](learn.md) | петля обучения: Meta/админка → оценка CP, лучшая версия файла, срезы по тегам (честные метки), план 70/30 |
| [dossier.md](dossier.md) | индекс маркетингового досье: углы A1–A24, персоны и ситуации, форматы по углу, сюжеты, запреты |
| [overview.md](overview.md) | схема трёх линий, словарь терминов, папки, свойства завода |
| [statics.md](statics.md) | статика: `plan` → `gen`/MCP → журнал → `ingest` → OCR → галерея → вердикты → `export`, `credits`, `redo` |
| [concepts-packs.md](concepts-packs.md) | концепты, оси, пачки (`pack`), `iterate`, формулы, очередь хуков, семантический аудит |
| [anim.md](anim.md) | анимированная статика: шаблоны, носители, фоны, музыка, рендер, QA, экспорт; статика с точным текстом (`anim still`) |
| [explainer.md](explainer.md) | ролик-пояснение для посадки: сцены кодом, бесплатный голос, субтитры, рендер 16:9 и 1:1, QA, одобрение, файлы под имена посадки |
| [reference.md](reference.md) | референсы: поиск в базе конкурентов, библиотеке видов и на Runneth, разбор картинки и ролика в карту, промпт с нашими словами, сверка с референсом, проверка на одинаковость |
| [video.md](video.md) | видео и смешанные заказы (`vif.py`): рецепты, леджер, исполнение, монтаж, 5 статусов QA |
| [presets.md](presets.md) | справочник всех файлов `presets/` и как их безопасно менять |
| [money-and-safety.md](money-and-safety.md) | где тратятся кредиты, подтверждения, журналы, восстановление, что запрещено |
| [qa.md](qa.md) | все проверки качества: гардрейлы, линтер досье, аудит, OCR, проверка PNG, QA анимации и видео |
| [development.md](development.md) | карта модулей, тесты, стражи, как добавить команду/ось/шаблон, цикл с Codex |
| [troubleshooting.md](troubleshooting.md) | типовые поломки и обходы |
| [decisions.md](decisions.md) | решения Max по заводу (с датами) |
| [history.md](history.md) | что значат BRIEF / REPORT / REVIEW в корне `factory/` |
| [reference/cli.md](reference/cli.md) | все команды и флаги, сгенерировано из кода |

## Пользователь просит…

| Просьба | Действие (кратко) | Деньги | Подробно |
|---|---|---|---|
| **Заказ по формату своими словами** («до и после», «асмр», «стена текста», «поменяй текст»…) | `python factory.py catalog route "<слова заказчика>"` → выполнить первую команду ответа; только общие слова — спросить, какой формат | у маршрута | [format-catalog.md](format-catalog.md) |
| **«Хочу статику / анимированную статику / видео»** (любой заказ креатива) | `python factory.py studio new --media static\|animated\|video` → вопросы раундами → `studio card` → «утверждаю» → `studio go --sample` → оценка → пак. Уже сказанное Max — сразу `--set`; «сделай как считаешь» — `--quick` (предложение, не согласие) | образец/пак — по кнопке исполнителя | [studio.md](studio.md) |
| «Что работает в рекламе? Что генерить дальше?» | `python factory.py learn next` (70/30), подробнее `learn report`; данные старше 3 дней — сначала `learn sync` | нет | [learn.md](learn.md) |
| «Анимированная статика как у Tixu, с музыкой или без» | `studio new --media animated` (картинка ChatGPT или Higgsfield → плавный зум, «без музыки» можно в рекламу) | ChatGPT 0 кр.; зум 0 кр. | [studio.md](studio.md) §5 |
| «Что в досье про угол A3?» | `python factory.py dossier angle A3` | нет | [dossier.md](dossier.md) |
| «Что умеет завод?» | `python factory.py capabilities --json`, `python factory.py anim capabilities`, `python vif.py recipes list` | нет | [overview.md](overview.md) |
| «Найди референс», «сделай как на этой картинке», «разбери эту рекламу», «покажи разные виды про эту боль» | `python factory.py reference find --media image --query "…"` или `reference spread --media image --direction "…"` → `reference take <id>` → `reference template` / `reference plan` | поиск бесплатно, разбор около 1 цента, генерация по кнопке | [reference.md](reference.md) |
| «Какие есть концепты?» | `python factory.py concepts list` (C01/C02 approved, остальные draft, включая C13–C15 для статик BRIEF-30 — сказать) | нет | [concepts-packs.md](concepts-packs.md) |
| «Что можно менять у C01?» | `python factory.py pack options C01 --json` | нет | [concepts-packs.md](concepts-packs.md) |
| «4 вариации C01, меняй эмоцию» | `python factory.py pack --concept C01 --vary emotion --change brand=on --model alt` → `show` → кнопка/«да» на N кр. → `gen --confirm-credits N` → `album` | **да** | [concepts-packs.md](concepts-packs.md), [statics.md](statics.md) |
| «Ещё таких, но спокойнее» (по картинке) | `python factory.py pack like <id> --batch <dir> --change emotion=calm`: наследует все настройки, модель и ratio, добавляет ремонт (`scene=S02` у C01), вердикт не пишет. `verdict … --v rework --more …` — только по вердикту человека | план нет, генерация да | [concepts-packs.md](concepts-packs.md) §3.5 |
| «Одобряю 2 и 4» | `python factory.py verdict --batch <dir> --id <item> --v approve` по каждой | нет | [statics.md](statics.md) §13 |
| «Сгенерь статики по матрице / по направлению» | `python factory.py plan --spread [--angle …] --n N` → `show` → оплата | **да** | [statics.md](statics.md) |
| **«Текст на поверхности» (урок 5): стикер, билборд, песок, зеркало…** | `python factory.py surface interview --file answers.json --save spec.json` (8 вопросов по одному) → `surface plan --file spec.json` (один образец или три разные поверхности) → `surface review --batch DIR --reviewer Max --evidence "…"` (Max читает точные промпты) → `gen --confirm-images 3` → `textcheck` → `verdict`; быстрый путь — `surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand` | ChatGPT 0 кр.; Nano Banana 2 / GPT Image 2 — по кнопке | [statics.md](statics.md) «Текст на поверхности» |
| «Генерация зависла / таймаут» | `python factory.py status --batch <dir>`, затем тот же `gen` — повторно не отправит | — | [money-and-safety.md](money-and-safety.md) |
| «Почему картинка заблокирована?» | `album --json` → `blocked_reason`, дальше развилка в [troubleshooting.md](troubleshooting.md): `text_fail`/`image_error` → `redo --model alt`; скачивание → `ingest`; `missing or stale job binding` → `status`; прочее → новый `pack` | redo — бесплатный план, оплата снова через кнопку/`gen` | [qa.md](qa.md), [statics.md](statics.md) §12 |
| «Выгрузи одобренное для CP» | `python factory.py export --batch <dir> --zip` — одобренные items батча и его одобренная переиспользованная база; `source_batch` в манифестах. В Drive/таблицу — отдельной задачей | нет | [statics.md](statics.md) §15 |
| «Сколько реально списано?» | MCP `transactions` → файл → `python factory.py credits --batch <dir> --transactions <файл>` | нет | [statics.md](statics.md) §16 |
| «Анимация C02 на плакате/телефоне» | `python factory.py anim pack --concept C02 --template A04 …` → `anim render` → `anim qa` → `anim album` | нет | [anim.md](anim.md) |
| «Какие шаблоны анимации есть?» | `python factory.py anim capabilities` | нет | [anim.md](anim.md) |
| «Статика с точным текстом без кредитов» | любой anim-пак → `python factory.py anim still --batch <dir>` (PNG финального кадра + QA technical/layout/copy/text) → `anim album` → `anim verdict … --still` (слова Max/CP) → `anim export --batch <dir> --stills` — только по просьбе Max | нет | [anim.md](anim.md) §4a |
| «Досье-карточка» (Contact record, Name/Phone/Address полосами) | `python factory.py anim pack --concept C13 --template A15 --layout-variant laptop --ratio 4:5 --size 3` (`flat`, `flat_record_first` 9:16/4:5; `paper` 9:16; `laptop` 4:5) → `anim still`; C13 — черновой текст | нет | [anim.md](anim.md) §5.11 |
| «Чеклист» (три пункта, заметка) | `python factory.py anim pack --concept C15 --template A16 --layout-variant notebook --ratio 9:16 --size 3` (`flat`, `dark`; `paper` — style-only алиас `flat`) → `anim still`; C15 — черновой текст | нет | [anim.md](anim.md) §5.11 |
| «Фейковое сообщение на телефоне» / «вопрос на фото» | `anim pack --concept C14 --template A04 --layout-variant message --ratio 9:16` / `anim pack --concept C02 --template A02 --layout-variant photo_scenario` → `anim still` | нет | [anim.md](anim.md) §5.11 |
| «Подключи новый фон» | `python factory.py anim art add …` (все поля проверки обязательны) | нет | [anim.md](anim.md) |
| «Почему анимацию нельзя в рекламу?» | музыка `prototype_only`; нужен лицензированный трек: `anim music import` → `anim music approve` (решение Max) | нет | [anim.md](anim.md) |
| «Видео 20 с UGC по C01, бюджет 30» | ровно 20 с — только через строки: `[{"concept":"C01","recipe":"ugc_presenter_sandwich","duration_s":20,"ratio":"9:16","n":1}]` → `python vif.py plan --from-file rows.json --research none --budget-credits 30 --dry` (`plan --concept` без длительности планирует 25 с). Копия C01 ≈ 22,4 с — честный отказ, предложить 25/30 с или другой хук; дальше показать → «go» → леджер/бюджет → `submit` по фазам | **да** | [video.md](video.md) §6.4, §7.1 |
| «Сколько осталось на видео?» | `python vif.py ledger show --json`: общий остаток `remaining` = cap − held; по бюджетной строке `budgets[<имя>].credits − budgets[<имя>].held`; held — резервы-оценки, не списания и не баланс Higgsfield; факт (`actual`) обычно неизвестен — так и сказать | нет | [video.md](video.md) §6.1 |
| «Добавь новый хук» | правка `presets/hooks.json` по [presets.md](presets.md) → `concepts check`/`audit` → тесты; затем пачка | нет | [presets.md](presets.md) |
| «Продолжи чужой батч» | сначала `status --batch <dir>` (статика) / `python vif.py status --batch <dir>` (видео), не новый план | — | [statics.md](statics.md) §9 |
| Разработчик: «добавь команду/ось» | код + `docs/` + `python docs_ref.py` + HERMES.md + тесты | — | [development.md](development.md) |

## Если в документации нет ответа

1. `python factory.py capabilities --json` и `--help` нужной команды — актуальный **интерфейс** (команды, флаги, оси, концепты). Это не процедура:
   у многих флагов нет пояснения в `--help`, смысл — в разделах выше.
2. Код раздела указан в конце каждой секции («Код: `file.py:функция`»).
3. Нашёл расхождение доков с кодом — прав код; исправь документ в том же изменении (и сообщи пользователю, если это меняет его решение).
# Дополнение 39

[Уроки: реестр, покрытие и приём новых материалов](lessons.md). [Отчёт волны 39](../REPORT-39.md) содержит срезы до/после, доказательства офлайн-проверок и оставшиеся исключения.
# Урок 10A

[Wall of text](wall-text.md): интервью, черновик в общем банке, ревью и Max approval, локальная подложка, пак до пяти текстов,
рендер 25–41 с без CTA/аудио, QA, альбом, человеческий вердикт и экспорт. Вход из чата пока напрямую под надзором Claude.

## Смысл до картинки

[Разбор смысла образца](meaning.md): почему у образца такой текст, что у нас такое же, учебник ошибок, живые вопросы по матрице. Обязателен перед размножением образца.
