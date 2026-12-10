# Справочник пресетов (`factory/presets/`)

`longread.json` — урок 17 ([statics.md](statics.md)): шаги подписи `beats`, лимит слов, длина абзаца, стили хука, форматы доказательства, виды картинки, запретные слова `banned`, маркеры призыва, обязательные слова о продукте `how_facts`, страница поста `page`, фото вариантов `plates`. `longread_posts.json` — посты урока 17 (`draft` агента, `approved` с доказательством человека; шаги — номера абзацев).

`mascot_story.json` — урок 16 ([video.md](video.md)): шаги сценария `beats`, лимит слов, ходы рассказа `modes`, линзы `lenses`, запретные слова `banned`, глаголы «увидеть» и «исправить», ложные убеждения `beliefs` (строка досье и цитата, маскот, антагонист, аллегория), модели видео `video` (предел клипа, кредиты в секунду), голос `voice`. `mascot_scripts.json` — сценарии урока 16 (`draft` агента, `approved` с доказательством человека и SHA текста; шаги — номера предложений).

`callout.json` — урок 15 ([statics.md](statics.md)): виды обращения `structures` (A–D, B недоступен по линтеру), роли `roles`, лимиты слов `limits`, безопасные зоны `safe_zone`, типы хуков-обращений `callout_hook_types`, исключённые хуки `excluded_hooks`, раскладки `layouts` и их вид `looks`, кандидаты `candidates` (обращение и мысль — ID хуков банка, фото — `art_id` реестра), веса `diversity`.

`rescue.json` — урок 14 ([video.md](video.md)): таблица инструментов урока `tools` (беда, где взять, плюсы и минусы, `available`: local / higgsfield / manual, модель Higgsfield), `problems`, пороги `limits` (предел липсинка 15 с, порог склейки, тишина, фон под речью −24 дБ, ровный шум до 2 дБ, совпадение со сценарием 0,9, допуск длины 0,15 с), дата проверки `checked_at`.

`infographics.json` — урок 13 ([statics.md](statics.md)): скелеты из образцов урока (`structure_en`, диапазон строк, семейство), `lesson_refs` (какой образец каким скелетом), палитры, банк цифр `facts` (значение, подпись, источник, `dossier_line` и `quotes`, которые машина ищет в строке досье), `truth_words`, идеи `ideas` (каждая строка с `source`), `refine`, `prompt_order`, `composition_en`, `format_en`, `diversity`. Правит задача разработки; строки идей — только из квиза, банка и досье.

`comparisons.json` — урок 11: дословные пары `comparison_scenes_seed.json`, закрытый словарь подписей,
датированные `max_decisions`, адаптации примеров и пилотные пороги (360 px: заголовок ≥16 px, подписи/CTA ≥12 px;
контраст ≥4,5). Сцены v2 с `idea`, `framing`, `placements` и словарь заморожены в `comparisons_policy.py`;
`comparison freeze --check` ловит дрейф. При разработке `python factory.py comparison freeze` обновляет хеши
проверенного каталога; это не review запроса и не одобрение картинки. `placements=["as_scene"]` запрещает
добавлять конфликтующее размещение. `headline_layout`: минимум Geist 68 px, максимум 84/92, полоса 300/330,
средний advance 0,56 em для консервативной оценки до трат. Выбранная тема dark/light хранится в спецификации.
L11.7/23/25/26 опираются на конкретные контрпримеры fix1; L11.44 partial, иллюстрация удержана.
Решения Max здесь не создаются автоматически; отсутствие разрешения подписи требует `--labels none`.

`ugc_story.json` — урок 8A: вопросы Q1–Q8, наблюдаемые ситуации, постановки из углов/персон досье, режимы съёмки, темп речи,
роли и приоритеты изображений. Это постановочные defaults, а не одобрение копии, референсов или денег. Маршрут — `vif.py ugc-story`.

`higgsfield-soul-styles-2026-10-19.json` — снимок 33 стилей Soul 2.0 и схемы модели `soul_2` (только чтение, 19.10.2026): id, имя, пригодность для нативной рекламы, допустимые пропорции завода (1:1, 9:16), цена — по котировке.

`emotion_hooks.json` — каталог урока 6 «эмоциональный хук» (волна 47): пять эмоций (лицо, тело, тело для селфи, звук, допустимые финалы), шесть ситуаций PersProtect (сцена без читаемого текста, триггер, видимые последствия по эмоции), финалы, подачи, ветки речи, постановка, правило первого кадра, длительности, окна слов, параметры QC и запрещённая проза каталога. Содержимое закреплено хешем `emotion_hook.REVIEWED`.

`diagnostics.json` — каталог урока 7 «превью диагностики» (волна 47): ниша PersProtect с алиасами, шесть подниш (угол досье + воронки
квиза), порядок персон по подниши и слова ситуаций персон, границы заголовка (слов) и набора параметров (3–7, до 4 вариантов), правило CTA
(исключения банка и шаблон кнопок проверки квиза), пять стилей с восемью конкретными свойствами (шрифт, палитра, сетка, карточки, иконки,
визуализация, изображение, настроение), элементом строки и подложкой, порядок стилей по персоне, семь ограничений с прозой промпта и
параметрами рендера, языки (доступные и недоступные с причиной), площадки с пропорциями (2:3 и 16:9 — недоступны, решение Max).

`quiz_snapshot.json` — снимок живых квизов PersProtect (волна 47): источник (URL бандла), время снимка, SHA-256 бандла и по каждой воронке
вопросы, варианты ответа (флаг `multi`) и кнопки. Это единственный источник строк-параметров урока 7; обновляется только в задаче разработки
по диффу `diagnostic quiz-import`.

`surfaces.json` — каталог урока 5 «текст на поверхности» (BRIEF-45): категории (с `context_cues` — словами быта персоны, по которым
интервью ранжирует примеры шага 4; у отдельных поверхностей — `surface_context_cues`) и тиры поверхностей, сами поверхности (сеттинг, зона
текста, взаимодействие, совместимые материалы, камера, люди в кадре, статус `active`/`needs_max_decision`, риски, формат оверлея), материалы →
начертания и текстуры, настроения → стили, ограничения кампании, пять техник хука → типы банка, запретные термины фреймворков, стыдящие слова,
диапазон слов 3–10, допустимые пропорции (⊆ инвентаря кода 1:1/4:5/9:16) и описания примеров страницы; `max_decisions` — датированные решения Max,
без которых поверхность с риском `*_requires_max` не планируется (риски привязаны к id в коде — `POLICY`; статус или `risk` в строке сами по
себе не разрешение; паттерны тона — регулярные выражения, граница слова в JSON пишется `\\b`, валидатор проверяет их исправность). Проза
строк проходит те же проверки содержания, что и черновики людей (без диктовки текста, капса, брендов, авторитета; тело/лицо и
интерфейсы/цены — по типу сцены, `SCENE_ALLOWANCE` в коде: портрет только у `face_skin`, диалог только у `system_dialog` и т. д.); **проза сцен
заморожена в коде** — `surfaces_policy.py → SCENE_SHA256` (правка JSON = дрейф, отказ до обновления таблицы в проверенной волне: `surface freeze`);
`doubt_routes` — слова маршрута возражений §8 досье по углам для шага 2 интервью (таблица, не текст). Своя поверхность добавляется не правкой файла,
а `surface draft` → `surface approve` человеком (`state/surface-drafts.json`); батч generated-маршрута (`mode=text_on_surface`) перед `gen` —
`surface review` Max на точные промпты (реестр `state/prompt-reviews.json`); оверлей-батч (`static_formats`) идёт по согласованиям волны 41. Код —
`surfaces.py`;
`model_routing.json → text_on_surface` — подсказка модели урока.

`fal.json` — офлайн-контракты Reve, FLUX Krea и Kling, допустимые поля и low/mid/high cfg;
USD-цены исходно null (`quote_required`), без выдуманной стоимости и без ключа API.
Декорации героя заданы в `hero_staging.SETTINGS`: podcast, stage, interview, workspace;
это авторские визуальные инструкции, не утверждения о профессии.

Волна 41: `static_formats.json` — 70 форматов, зоны, слоты банка, плата/локальный оверлей, refs только layout/style,
сигнал корпуса и статусы; `static_formats/` — отдельный HTML-шаблон каждого формата для `anim still`.
`static_execution.json` — 16 раскладок, 8 шрифтовых профилей с OFL/честным fallback, квота новизны, расстояние showcase, доля своих 70 %.
`verified_facts` в этом файле пока пуст: рейтинг/бейдж требуют `{verified: true, source: "проверенный источник", text: "точная строка"}`
под ключом `rating` или `badge`. Факт копируется в снимок и сверяется с банком перед локальной отрисовкой; неизвестные значения не подставляются.
`styles.json` получил 11 стилей только для нового пути; `concepts.json` — `visual_variants` без изменения утверждённого текста.
`lessons.json` связывает исполнения L1/L3 с библиотекой; исходный взвешенный балл не меняется. `lessons coverage --variety` показывает отдельные количества.

Волна 39: `lessons.json` — полный реестр приёмов с file:line и исполняемыми доказательствами ([lessons.md](lessons.md)); `model_routing.json` — подсказки HF-моделей/цен без автоматической траты; `video/lesson_prompt.json` и `video/lesson_request.json` — примеры адаптера с движением, без новых рекламных строк. В `visual_profiles.json` добавлены wardrobe/wardrobe_prompt, lighting/camera и negative_space_roi. Только новые rev3-пути используют natural_daylight/editorial_magazine; старый editorial не менялся. Most Aware в angles/hooks повторно использует авторские строки PrA. Шаблоны anim pack не расширены.

CP ([cp.md](cp.md)): `cp.json` — квота 300/неделю, 4/ставку, critic, strategist_model/critic_model;
`cp_bet.schema.json` — закрытая схема ответа; `cp_strategist.md` и `cp_critic.md` — промпты Claude,
без изменений волны 3. Команды `personas add` и `hooks draft/approve` изменяют соответствующие
пресеты через проверки; approve выполняет человек. Агент не редактирует пресеты вручную.

Пресеты — данные, из которых завод детерминированно собирает копию и промпты: направления, форматы, персоны, стили, хуки, сцены, эмоции,
концепты, гардрейлы, модели. Код их не дублирует. Этот файл — что лежит в каждом файле, кто его читает, как безопасно добавить запись
и чем проверить правку. Как пресеты превращаются в пачки — [concepts-packs.md](concepts-packs.md); статика целиком — [statics.md](statics.md).

> **Правка пресетов — задача разработки, не операция чата.** Hermes и оператор пресеты не меняют (правило Max). Любая правка —
> с проверкой `concepts check` и тестами (см. [development.md](development.md)); `hooks refresh` и `dossier_import.py --write` тоже правят пресеты.

## Как пресеты загружаются

`prompt_builder.py:load_presets()` читает папку каждый запуск команды (кеша на диске нет):

| Файлы | Обязательность | Если нет файла |
|---|---|---|
| `angles.json`, `formats.json`, `personas.json`, `styles.json`, `hooks.json`, `guardrails.json`, `models.json` | обязательны | трассировка, команда не работает |
| `criteria.json` | опционально | встроенный критерий (`DEFAULT_CRITERIA`, те же пороги) |
| `style_examples.json`, `brief.txt` | опционально | `[]` / `""` |
| `scenes.json`, `emotions.json`, `concepts.json`, `archetypes.json`, `vibes.json`, `brand.json` | опционально для старого пути, **нужны** для концептов | пустые — концепты и оси урока не работают |

`concepts.json` может быть списком или объектом `{"concepts": [...], "hook_meta": {...}}` (сейчас — объект); `emotions.json` — объектом
`{"emotions": {...}, "aliases": {...}}`. Подпапки `anim/`, `video/` и `explainer/` читают свои модули, не `load_presets`.

## Отпечаток пресетов и что ломается после правки

`factory.py:presets_fingerprint()` — первые 12 hex SHA-256 по **верхнеуровневым** `presets/*.json` + `prompt_builder.py` + `factory.py`
(не входят: `brief.txt`, `CHANGES-dossier.md`, `anim/`, `video/`, `concepts.py`, `pack.py`, `lint.py`). Пишется в `batch.json → presets_hash`,
в манифест `export`, печатается `capabilities` (`factory <версия> presets <hash> · manual OK`). **Ничего его не сверяет** —
это метка «какими правилами сделан батч». Реальные последствия правки:

| Что произойдёт | Почему | Что делать |
|---|---|---|
| `gen` откажет по уже спланированной, но не сгенерированной пачке концептов: `lint/audit blocked: … effective_snapshot_truth` (код 2) | перед отправкой `gen` пересобирает промпт из сохранённого снимка по **текущим** пресетам и сверяет с `prompt` | перепланировать пачку (`pack`/`plan` заново); старый batch не трогать |
| `gen` откажет по линтеру | линтер тоже прогоняется заново по текущему `guardrails.json` | то же |
| `pack` не переиспользует прежнюю базу и делает новую платную | база ищется по точному совпадению промпта | осознанно: показать Max новую цену |
| Старые промпты перестают считаться дублями | дубль = точное совпадение промпта | — |
| Падают тесты, закрепляющие значения | например, ровно 11 концептов, 5 рецептов, сигналы именованных хуков, `default_ratios`, возраст в `look`, фикстуры `tests/fixtures/plan11.json`, `rehearsal11.json` | обновить тест в той же задаче, если правка намеренная |
| Меняется видео и анимация | `concepts.json`, `angles.json`, `personas.json`, `guardrails.json`, `brand.json`, `hooks.json` читают также `vif_*.py` и `anim*.py` | гонять их тесты (нужен ffmpeg), см. [anim.md](anim.md), [video.md](video.md) |
| В подписях `album`/`pack options` новое значение показано сырым id | русские подписи осей и значений зашиты в `pack.py → LABELS` (сцены S01–S18, 8 персон, 11 эмоций, 9 стилей, 8 форматов) | добавить подпись в `pack.py` (код) |

В памяти процесса есть только два служебных кеша — `_hook_lookup` (поиск хука по тексту) и `_repair_memo` (на один аудит); на диск ничего не пишется.

### Проверка после любой правки

```sh
python factory.py concepts check            # валидация библиотеки + план базы каждого концепта × формата + линтер + полный аудит; нужно: код 0, "0 conflicts"
python factory.py hooks rank --angle spam_calls
python factory.py pack options C01 --axis hook
python factory.py capabilities              # пресеты грузятся; presets_hash изменился
python factory.py presets                   # направление × число usable-хуков × форматы
python -m unittest discover -s factory/tests -t .          # из корня проекта: все тесты (anim/vif — нужен ffmpeg на PATH)
python -m unittest factory.tests.test_concepts factory.tests.test_concept_audit factory.tests.test_dossier_rules factory.tests.test_hook_queue factory.tests.test_lint factory.tests.test_docs
```

Пробная пачка — только в песочницу: `python factory.py pack --concept C01 --model alt --out <tmp>/out --state <tmp>/state`.
`python factory.py presets --html --out <dir>` пишет `presets.html` в `<dir>` (по умолчанию — в `factory/out`).

---

## Файлы по одному

### `angles.json` — направления продукта (6)

`spam_calls`, `data_brokers`, `identity_theft`, `scammers`, `fake_sites`, `leaks` — колонки «Матрицы» книги CP.

| Поле | Для чего |
|---|---|
| `id`, `label` | ключ; `label` идёт в HERO форматов без человека («ad about spam calls») |
| `promise`, `short_promise`, `reveal`, `sa_sub`, `pra_sub` | подзаголовок по осознанности: PA — `short_promise`/`promise`, UA — `reveal`, SA — `sa_sub`, PrA — `pra_sub` |
| `pains` | боли: первая — в HERO старого пути, две первых — в сгенерированную историю |
| `proof_points` | единственный белый список чисел в копии (вместе с хуком) |
| `chat` | 3 реплики `["in"/"out", текст]` для `chat_screenshot` |
| `before_context`, `after_context` | контекст HERO в концептах («during a morning of repeated unwanted calls» / «after …, now relieved») |
| `explain` (2–3), `bullets` (2–4), `explainer_sub` | слоты `text_density=explainer` |
| `density_story` | абзац `text_density=story` |
| `static_formula_roles`, `static_formula_story_roles`, `static_formula_source` | роли формул по умолчанию (problem, pain, before, after, mechanism, feature, advantage, benefit, offer, proof, story, cta) |
| `word_rule`, `density_source` | справочные; правило «scam, не spam» на самом деле зашито в код (`WORD_RULE_ANGLES` = scammers, fake_sites, identity_theft) |

Пример: `"spam_calls": {"short_promise": "We ask the sites that sell your number to take it down, and re-check every 30 days", "proof_points": ["Removal requests filed for you, no opt-out forms", "Re-checked every 30 days", "Free check of your email against known breaches", "30-day money-back"], "static_formula_roles": {"problem": "Blocking hides one caller.", …, "cta": "Check your email free."}, …}`.

Читают: `prompt_builder.py` (`make_copy`, `allowed_number_sources`, `build_prompt`, `build_concept_prompt`), `concepts.py` (`resolve_snapshot`, `validate_concepts`),
`vif_script.py`/`vif_plan.py` (видео), `dossier_import.py` (только список id через `angle_for`).
Правка: числа в `explain`/`bullets` должны быть в `proof_points`; строки проходят гардрейлы — иначе `concepts check` → `library_validation`.
Новое направление — задача разработки: сцены с ним в `scenes.json → angles`, хуки, концепт, при необходимости `WORD_RULE_ANGLES` и `dossier_import.angle_for`.

### `formats.json` — форматы статики (8)

`character_text`, `alert_card`, `chat_screenshot`, `casting_card`, `story_note`, `before_after`, `meme_text`, `ugc_selfie`.

| Поле | Для чего |
|---|---|
| `ratios` | допустимые кадры (например, `story_note`: 4:5, 9:16 — без 1:1) |
| `layout_prompt`, `layout_prompt_concept`, `controlled_layout`, `density_layout` | текст COMPOSITION: старый путь / концепты / при `text_side`·`framing` / при `text_density` |
| `text_slots`, `story_style` (`paragraph`/`bubbles`), `fixed_labels` | слоты копии и обязательные подписи (`Dramatization`, `Illustrative example`, `BEFORE/AFTER/Removal requested`) |
| `hook_types` | типы хуков формата — только старый путь (`pick_hook`) и `hooks rank --format`; концепты смотрят лишь `allowed_formats` хука |
| `styles` / `concept_styles` | фото-стили: старый путь / концепты (здесь же урочные `flash_lit`…`studio`) |
| `concept_text_densities` | допустимые `text_density` (у `chat_screenshot` — ни одной) |
| `copy_only` | формат рисует только текст: сцены с телефоном/ноутбуком запрещены (`casting_card`, `meme_text`) |
| `meta_risk` | флаг риска в items (`casting_card` → `personal_attributes`) |

Пример (`character_text`): `{"ratios": ["1:1","9:16","4:5"], "text_slots": ["hook","sub","cta"], "hook_types": ["question","direct_command",…], "concept_text_densities": ["hook","hook_sub","hook_sub_cta","explainer","story"], "concept_styles": ["iphone_ugc",…,"studio"]}`.

Читают: `factory.py` (старый путь, `hooks rank`), `concepts.py`, `prompt_builder.py`, `lint` через `fixed_labels`.
**Новый формат — задача разработки:** в коде зашиты `NO_PERSON_FORMATS` (форматы без человека), `default_style()` по id формата, особые ветки
`before_after`/`chat_screenshot`/`story_note`, русская подпись в `pack.py`. Добавить только JSON-запись недостаточно.

### `personas.json` — персоны (8)

Семь покупателей с тегом досье `P1…P4` (`woman_55`, `man_48`, `mom_38`, `grandpa_68`, `dad_52`, `widower_62`, `grandma_74`) и `woman_29`
(`dossier: null` — не покупатель, только тесты копий Guardio; в концепты и автокастинг не попадает).

| Поле | Для чего |
|---|---|
| `look_neutral` | HERO в концептах — внешность **без** выражения (выражение даёт только эмоция; аудит `persona_fixed_emotion`) |
| `look`, `setting`, `emotion`, `situations` | старый путь: внешность, место, выражение по умолчанию, моменты сцены; `look`/`setting` берёт и видео |
| `story_context` | первая фраза сгенерированной истории; её числа разрешены в копии |
| `dossier` | `P1`…`P4` — совпадение с тегами концепта и хука |
| `casts` | `hero` / `hero+granddaughter` — какие сцены допустимы |
| `label`, `pronoun` | для людей (код `pronoun` не читает) |

Пол героя код определяет по словам в `look_neutral` (man/male/grandfather/widower/dad против woman/female/grandmother/mom) — от этого зависят
проверки `cast` хука. **Добавить персону:** запись со всеми полями, тег `dossier`, слова пола в `look_neutral`, возраст в `look` согласован с `label`
(тест `test_persona_ages_match_their_labels` проверяет три персоны), русская подпись в `pack.py → LABELS["persona"]`; затем `concepts check`.

### `styles.json` — стили рендера (9)

`iphone_ugc`, `editorial`, `dark_dramatic`, `flat_illustration`, `screenshot_ui`, `flash_lit`, `cinematic`, `vintage_film`, `studio`.
Поля: `prompt` (LIGHTING AND RENDER), `concept_prompt` (вариант для «controlled» ветки, есть у `studio`), `medium` (`photo`/`illustration`/`ui` — проверяется),
`default_model` — **модель по умолчанию**, если `--model` не задан (`nano_banana_pro` у фото, `gpt_image_2_5` у `flat_illustration`/`screenshot_ui`), `label`.
Читают `prompt_builder.py`, `concepts.py`, `factory.py:_model_for`. В коде зашиты списки `PHOTO_STYLES`, `PORTRAIT_STYLES` и урочные стили
(`flash_lit`, `cinematic`, `vintage_film`, `studio` — только `character_text`/`ugc_selfie`, включают бренд в `plan`). Новый стиль станет доступен концептам,
только если внести его в `formats.json → concept_styles` (для форматов с человеком).

### `hooks.json` — банк хуков (169, `use: true` у 120)

Каждая запись — один заголовок. Источники: тесты PersProtect с реальными цифрами, копии Guardio, банк досье §12 (через `dossier_import.py`), дописанные строки §11/§9.

| Поле | Для чего |
|---|---|
| `id` | стабильный `H001`… — **обязателен** (по нему `--change hook=`, `hook_ids`, `hook_meta`) |
| `text`, `angle`, `type` | заголовок дословно; направление; тип (`question`, `myth_bust`, `story`, `data`, `proof`, `casting`…) — тип `story`/`story_irony` даёт метку «Dramatization» |
| `awareness`, `personas` | уровни `UA/PA/SA/PrA` (нет — `PA`) и теги `P1…P4` (нет — любая покупательская персона) |
| `signal`, `use` | класс очереди и допуск: `use: false` (лузеры, `policy`, заблокированные 🔒) в план не попадают без `--include-losers` |
| `stats` | spend, purchases, cpa, subs_stripe, files, concepts, period, source, earlier — по ним `hooks refresh` считает `signal` |
| `attribution` | источник статистики → подпись `Source: …` на картинке; числа из неё разрешены; без неё линтер блокирует статистику и превосходные степени |
| `allowed_formats` | хук только в этих форматах (доказательство пришло оттуда) |
| `recipe` | рецепт доказанного исполнения: `scene`, `visual`, `sub`, `mechanism`, `keep`, `avoid`, `source_files` (5 хуков) |
| `season` | `{"from": "MM-DD", "to": "MM-DD", "why": …}` — в окне непроверенный хук поднимается в очереди |
| `meta_risk` | флаг риска в items (`profanity`, `self_deprecating_tone`, `personal_attributes`) |
| `source`, `note`, `signal_manual`, `exposure_rule`, `medicare` | справочные (код их не читает; Medicare ловит линтер по тексту) |

Пример: `{"id": "H069", "text": "Fake 'Medicare' calls before breakfast again?", "angle": "spam_calls", "type": "already_happened", "awareness": ["PA"], "personas": ["P1"], "signal": "dossier", "use": true, "season": {"from": "10-01", "to": "12-07", "why": "Medicare Open Enrollment …"}}`.

Читают: `factory.py` (очередь, `bank_hook`, `pick_hook`, `cmd_hooks`), `concepts.py`, `pack.py`, `lint.py` (по тексту: `signal` winner/signal/test смягчает запретные слова в хуке до предупреждения), `vif_plan.py`, `anim`.
**Добавить хук:**
1. Дописать запись с новым уникальным `id` (следующий `H…`), `text` (английский, проходит линтер досье: без возраста-обращения, фактов о зрителе,
   счётчиков сайтов, обещаний «calls stop», «free» рядом с удалением; «free» в заголовке концептов вообще недоступно), `angle`, `type`, `awareness`,
   `personas`, `signal` (`draft`/`dossier`/`test`), `use: true`, `source`; для статистики — `attribution`.
2. Добавить `hook_meta[id] = {"cast": "neutral", "subject": "general"}` в `concepts.json` (необязательно — по умолчанию так и считается;
   неверный `hook_meta` ломает валидацию).
3. При желании — id в `hook_ids` концепта (уровень, направление, теги и форматы должны совпадать).
4. Проверить: `hooks rank --angle <направление>`, `pack options C01 --axis hook --all`, `concepts check`, тест `test_dossier_rules`
   (`test_every_usable_bank_hook_plans_clean_in_process` прогоняет каждый usable-хук через планировщик и линтер).
Цифры `stats` вносятся вручную, затем `python factory.py hooks refresh` (перезапишет `hooks.json`, формат `indent=1`).

### `criteria.json` — критерий теста (Max 30.09.2026)

```json
{"winner": {"min_purchases": 5, "max_cpa": 87}, "proven": {"min_purchases": 5, "max_cpa": 130},
 "promising": {"min_purchases": 2, "max_cpa": 130}, "loser": {"min_spend_no_purchase": 150, "max_cpa_with_purchases": 150},
 "explore_every": 3}
```

Читают: `core.py:signal_from_stats` (`hooks refresh`, `learn`), `pick_hook`/`explore_sequence` и `vif_plan.py` (`explore_every`).
`version`, `target_cpa_usd`, `tiers`, `notes` — справочные (порядок уровней задан в коде, `factory.py:TIERS`). Тест закрепляет порог winner.
После правки порогов — `hooks refresh` (меняет сигналы) и `hooks rank`.

Блок `cp_result` (с 05.10.2026, BRIEF-35) — правило оценки книги CP (Result 1–5), перенесённое из `sheets/concept_sync.gs` (`CS.RULE`,
решение Max 21.09): `min_spend_early` 50, `max_cpc` 3, `max_cpl` 15, `max_cpa` 130, ступени `tiers` по расходу. Читает `learn.py:score_result`;
`tests/test_learn.py` сверяет числа с `concept_sync.gs` — правка в одном месте без другого роняет тест.

### `learn_map.json` — мост «теги рекламы ↔ словарь завода и досье» (BRIEF-35)

Руками, с источником; читают только `learn.py` и `studio.py`. Ключи: `quiz_to_angle`, `pain_to_angle` (направление/боль из реестра админки →
направление завода; направление — по квизу, решение CP 24.09), `angle_ru`, `dossier_angles` (A1–A24 → направления завода, один-ко-многим), `seasons`
(календарные окна углов досье, сейчас A3 Medicare 10-15..12-07), `hook_type` (тип хука реестра → тип банка; `null` — соответствия нет),
`style_to_format`, `persona_age`, `competitor_directions` (что считается долей 30 % «scam / scam calls»), `smoothing_k`,
`concentration_share` (доля лидера для метки «держится на …»), `fatigue` (окна изменения во времени), `quota` (70/30, решение Max 05.10).
Правка не меняет планировщик — только варианты и пояснения студии и `learn next`. Подробно — [learn.md](learn.md).

### `guardrails.json` — гардрейлы и правила линтера

| Поле | Кто читает | Действие |
|---|---|---|
| `forbidden_brands` (71), `forbidden_claims` | `prompt_builder.check_guardrails` | бренд/утверждение в копии → `GuardrailError`, код 2 (подпись `Source:` освобождена) |
| `style_negatives` | `build_prompt`/`build_concept_prompt` | секция NEGATIVES **каждого** промпта |
| `forbidden_words` (47), `age_callout_patterns`, `viewer_fact_patterns`, `site_count_pattern`, `outcome_patterns`, `removal_fact_patterns`, `ai_voice_patterns`, `free_product_patterns`, `lookup_patterns` | `lint.py:lint_item` | блок линтера досье (код 2 в `plan`/`pack`/`gen`; `lint --batch` — код 2) |
| `number_rule`, `notes` | — | справочные |

Те же гардрейлы применяют видео (`vif_copycheck.py`) и анимация (`anim_compile.lint_copy`). Изменение `style_negatives` меняет все промпты →
все спланированные несгенерированные пачки придётся перепланировать. После правки: `concepts check`, `python factory.py lint --batch <dir>` на свежем
батче, тесты `test_lint`, `test_dossier_rules`.

### `models.json` — модели и деньги

```json
{"default": {"model": "nano_banana_pro", "params": {"resolution": "1k"}, "cost_credits": 2},
 "alt": {"model": "gpt_image_2_5", "params": {"resolution": "1k", "quality": "high"}, "cost_credits": 1.5, "medium_cost_credits": 0.5},
 "ratios": ["1:1", "9:16", "4:5"], "max_credits_per_batch": 60, "display_names": {…}, "default_ratios": [...]}
```

`cost_credits` → `est_credits` items и сумма для `--confirm-credits`; `max_credits_per_batch` — кап `plan`/`pack`/`iterate`/`redo` (обход — только
`--max-credits` по решению Max); `ratios` — допустимые `--ratios`; `display_names` — имена моделей в выписке для `credits`.
`medium_cost_credits`, `default_ratios` код не читает (`default_ratios` закреплён тестом). `gen` поддерживает только `nano_banana_pro` и `gpt_image_2_5` —
новая модель требует кода. Цены менять только по повторяющейся дельте в `credits` на нескольких батчах (см. [money-and-safety.md](money-and-safety.md)).

### `concepts.json` — библиотека концептов + `hook_meta`

Поля концепта, `approved/draft`, `hook_meta` — подробно в [concepts-packs.md](concepts-packs.md#1-концепт-как-сущность). Читают `concepts.py`,
`pack.py`, `factory.py` (`concepts`, `capabilities`), `anim.py` (концепт пачки анимации), `vif_concepts.py` (видео).

**Добавить концепт** (задача разработки):
1. Запись: `id` (новый `C…`), `name`, `dossier_angle` (только из `A1, A2, A4, A5, A8, A10, A11, A19, A20, A22, S10.5` — иначе правка
   `concepts.py`), `angle`, `formula`, `trigger_stack` (из фиксированного набора), `emotion`, `emotion_arc`, `scene`, `alt_scenes`, `hook_ids`,
   `hook_scenes` (`{}` если нет), `personas`, `formats` (первый — формат базы; его кадры должны включать 1:1, иначе в чате нужен `--ratios`),
   `awareness`, `status: "draft"` (`approved` — только A1), `source`, `note`.
2. Совместимость, которую проверяет `validate_concepts`: хуки — `use: true`, того же направления, с уровнем концепта, с тегами персон концепта,
   с пересечением `allowed_formats`; сцены — направление концепта в `angles`, подходят по человеку каждому формату, для `before_after` — с `panels`.
3. Для формул — `static_formula_roles` (и `*_story_roles`), если ролей направления не хватает; для `story`/`chat` форматов — `story`/`chat`.
4. Проверить: `concepts show C13`, `concepts check` (код 0, 0 конфликтов), `pack options C13`, пробная пачка в песочницу. Обновить тест
   `test_concepts` (закреплено ровно 11 концептов) и строку в HERMES.md, если меняется чат-сценарий.

### `scenes.json` — сцены (18, `S01…S18`)

Сцена — место, момент, реквизит, свет и ракурс одним целым; эмоция лица — отдельно.

| Поле | Для чего |
|---|---|
| `person` | `required` / `none` / `optional` — с какими форматами совместима |
| `location`, `moment`, `props`, `cast` | ENVIRONMENT; `cast`: `hero` или `hero+granddaughter` |
| `time_state` | `before` / `after` / `either`; **обязан совпадать** с прочтением `moment` по словам («has just answered», «another call», «waiting for the doctor», «at dawn» → before; «weeks later/after» → after) |
| `screen_text` | `null`, `"Unknown"` или `"Unknown caller"` — единственное, что можно на экране |
| `visual_person`, `visual_object` | ракурс в COMPOSITION для форматов с человеком / без |
| `*_illustrated` (`location_`, `props_`, `visual_person_`, `visual_object_`, `controlled_visual_`, `density_visual_`…, `panels_`, `moment_`) | варианты для не-фото стилей |
| `controlled_visual`, `density_visual`, `density_visual_object` | ракурс при `text_side`/`framing` и при `text_density` |
| `moment_object`, `props_object` | момент и реквизит без человека (есть у двух сцен) |
| `still_life` | обязателен, если `person` ≠ `required` (сцена без человека) |
| `hero_object` | предмет-герой для архетипа `object` |
| `headshot_compatible` | можно ли `framing=headshot` |
| `subject` | тема (`blocking`, `identity`, `paperwork`, `recurrence`, `missed_call`…) — должна совпадать с `subject` хука из `hook_meta` |
| `cast_roles` | пол ролей (`{"hero": "neutral"}`) — проверка против персоны |
| `panels` | для `before_after`: `left_label`, `left`, `right_label`, `right`, `stamp`, `subject`, `cast_roles` |
| `angles` | направления, где сцена допустима |
| `source_recipe` | id хука, чей рецепт адаптирует сцена (S11 ← H002, S12 ← H004, S13 ← H003, S14 ← H037) |
| `label`, `dossier`, `visual` | подпись (галерея), источник, ракурс старого пути |

Читают: `concepts.py` (валидация, совместимость, аудит), `prompt_builder.py:build_concept_prompt`, `outputs.py` (подпись в галерее), `vif_concepts.py`,
`anim` (выбор фона по сцене — `anim/art_selection.json`). **Добавить сцену:** все обязательные поля (`location`, `moment`, `props`, `cast`, `time_state`,
`screen_text`, `visual_person`, `visual_object`, `still_life` при необходимости), `angles`, `subject`; слова момента согласовать с `time_state`;
подпись в `pack.py → LABELS["scene"]`. Аудит рендерит каждую сцену во всех стилях — `concepts check` должен дать 0 конфликтов.

### `emotions.json` — эмоции (11) и алиасы

`{"emotions": {"annoyed": {"id", "label", "face", "body", "arc_role", "dossier"[, "mixed_state_justification"]}, …}, "aliases": {"ashamed but composed": "ashamed_but_composed", …}}`.
`face` + `body` идут в HERO; `arc_role` (`before`/`after`/`either`) обязан совпадать с прочтением текста: слова «до» — annoyed, worried, embarrassed,
ashamed, tired, skeptical, tense shoulders, lowered gaze, slightly shaken; «после» — relieved, at ease, calm, peaceful, in control, relaxed shoulders,
unhurried. Смесь допустима только с `mixed_state_justification`. Сейчас before: annoyed, worried, ashamed, tired_knowing, skeptical, ashamed_but_composed;
after: relieved, in_control, calm, shaken_but_relieved; either: determined.
Читают `concepts.py`, `prompt_builder.py`, `vif_*`. Новая эмоция — плюс подпись в `pack.py → LABELS["emotion"]`, затем `concepts check`.

### `archetypes.json` — тип героя (6)

`peer` (`default: true`, без добавки), `aspirational`, `expert` (без формы, значка, «FTC/police»), `striking`, `object` (`person: none`), `stylized`
(`medium: illustration` + `render_prompt`). Поля: `id`, `person` (`required`/`none`/`optional`), `arc_roles`, `medium`, `prompt`, `render_prompt`, `default`.
Валидация: `id` = ключ и есть `prompt`. Аудит узнаёт архетипы **по фразам в `prompt`** («in-control version of the viewer», «trustworthy plain-clothes explainer»,
«animated-series character») — переписав их, можно выключить проверки; после правки — `concepts check`.

### `vibes.json` — типаж (6)

`african_american`, `east_asian`, `latino`, `european`, `south_asian`, `mixed`; поля `id`, `prompt` («… heritage, natural everyday appearance.»).
Добавляется в HERO вместе с «Synthetic adult face with no celebrity likeness.». Читает `prompt_builder.py`; валидация — `id` = ключ и `prompt`.

### `brand.json` — фирменный стиль (токены persprotect.com)

`headline_font` (Geist), `palette` (ink #16181B, accent #0E93B8, …), `cta_button` («solid #0E93B8 rounded button with white text») — при `brand=on`
идут в TYPOGRAPHY, аудит `brand_typography` проверяет, что все три строки там есть. `tokens`, `source` — справочные. Также читает видео (`vif_brand.py`).

### `style_examples.json` и `brief.txt` — справочные тексты досье

`style_examples.json` — пары `{"yes": …, "no": …}` (как говорить / как нельзя), `brief.txt` — бриф копии (PRODUCT, VALUE PROP, PAINS, MECHANISM, PROOF…).
`load_presets` кладёт их в `presets["style_examples"]` и `presets["brief"]`, но генерация их **не использует** — это материал для людей и для
агента, который предлагает новые хуки. Оба файла перезаписывает `dossier_import.py --write`. Тест проверяет, что бриф начинается с `PRODUCT:`.

### `CHANGES-dossier.md` — отчёт последнего импорта досье

Пишется `dossier_import.py --write` (только когда что-то изменилось): сколько хуков разобрано/добавлено/обновлено, первые 10 добавленных, список
запретных слов. Код его не читает.

### `anim/` — пресеты анимированной статики

`art_selection.json` (какие фоны к каким сценам/направлениям, носители A04/A06, фото-полосы), `placements.json` (безопасные зоны кадра, `unverified_meta_zones`),
`profiles.json` (`font_profile`, `color_profile`, `style_profile`, `timing_profile`), `readability.json` (минимальные кегли и контраст по ролям),
`template.css`, `template.js` (общая вёрстка и сборщик слоёв), `templates/<A01…A16, L0>/template.json` (шаблоны). Подробно — [anim.md](anim.md).

### `video/` — пресеты видео

`recipes.json` (рецепты видео: шаблоны промптов концептов, голоса, пол персон, подсказки цены), `recipes_research.json` (исследованные рецепты с
хешем источника и замечаниями). Подробно — [video.md](video.md).

Код раздела: `prompt_builder.py:load_presets`, `factory.py:presets_fingerprint, cmd_presets, _model_for`, `concepts.py:validate_concepts`,
`static_exec.py:submit_batch`, `pack.py:LABELS`.

---

## `dossier_import.py` — импорт досье в банк хуков

Отдельный скрипт (не подкоманда `factory.py`). По умолчанию **только печатает diff**, ничего не пишет.

```sh
python dossier_import.py --dossier ../outputs/research-dossier-2026-10-02/DOSSIER.md            # из factory/: unified diff + {"parsed", "added", "updated", "skipped_locked"}
python dossier_import.py --dossier ../outputs/research-dossier-2026-10-02/DOSSIER.md --write    # записать (только в задаче разработки)
```

Что разбирает в Markdown досье:
- **§12** — хуки: заголовки `### <Тип> (N)` → `type` (Problem agitation → `already_happened`, Confession → `story`, Contrarian → `myth_bust`, Data → `data`…;
  неизвестный заголовок — ошибка), строки `N. "хук" [PA][P1] …`. Направление — по ключевым словам (`angle_for`), `awareness`/`personas` — из квадратных
  скобок, 🔒 → `use: false`, у `proof`/`data` число вне разрешённого списка → `use: false`, `*Grounding:*` → заметка `Source: …`.
  Новым хукам ставится `signal: "dossier"`, `source: "dossier 2026-10-02 §12 #N …"`.
- **§9** — абзац `Words to avoid:**` → `guardrails.json → forbidden_words` и таблица «So yes / so no» → `style_examples.json`.
- **§15** — первый блок кода → `brief.txt`.

Как сливает: хук ищется по нормализованному тексту (регистр, пробелы, пунктуация); найденному только дописываются отсутствующие
`awareness`/`personas`/`exposure_rule` (`use`/`signal` не трогаются); ненайденный добавляется в конец с первым свободным `H###`.
В `guardrails.json` списки `forbidden_words`, `age_callout_patterns`, `viewer_fact_patterns` объединяются с новыми:
существующий порядок первым, ручные значения сохраняются. Остальные списки не меняются; собственный `site_count_pattern`
сохраняется и дополняется стандартным паттерном через альтернативу, если его ещё нет.
`style_examples.json` и `brief.txt` перезаписываются целиком; при изменениях пишется `CHANGES-dossier.md`.
Отступ каждого существующего JSON определяется по файлу (банк с `indent=1` остаётся таким); окончания LF.
Повторный `--write` без изменений побайтно идемпотентен.

BRIEF-29 устранил потерю ID, ручных запретов и отступа на текущем банке. Изменённые после досье тексты всё ещё считаются другими хуками:
сначала прочитайте diff, затем пишите только в разрешённой задаче разработки. Это не разрешение менять production-пресеты.
После записи — `python factory.py concepts check` и тесты (`test_dossier_import`, `test_dossier_rules`, `test_hook_queue`, `test_brief29`).

Код: `dossier_import.py:parse_dossier, merge_hooks, import_dossier, main`.

---

## Расхождения со старыми доками (на 04.10.2026)

| Файл | Что написано | Что в коде |
|---|---|---|
| README.md, «Пресеты» | `styles.json (5)` | 9 стилей (добавлены `flash_lit`, `cinematic`, `vintage_film`, `studio`) |
| README.md, «Пресеты → hooks.json» | `winner`/`signal` — ≥ 3 покупок и CPA ≤ $130; `loser` — ≥ 3 покупок и CPA > $130; `low_data` < 3 покупок | пороги из `criteria.json`: winner ≥5/$87, proven ≥5/$130, promising ≥2/$130, loser $150 без покупки или ≥2 покупок и CPA > $150 (`factory.py:signal_from_stats`) |
| README.md, «Нейминг» | `presets_hash` — «отпечаток пресетов и билдера» | хеш только верхнеуровневых `presets/*.json` + `prompt_builder.py` + `factory.py`; `concepts.py`, `brief.txt`, `anim/`, `video/` не входят; нигде не сверяется (`factory.py:presets_fingerprint`) |
| README.md, «Кто что решает» | «CP: … Новые хуки/форматы — правкой `presets/*.json`» | новый формат требует кода (`NO_PERSON_FORMATS`, `default_style`, `pack.py:LABELS`); новый хук требует `id`; `approved` — только A1 (`concepts.py:validate_concepts`) |
| README.md, «Досье продукта» / `dossier_import.py` | импорт досье как штатный путь | импорт — задача разработки; после BRIEF-29 ID, ручные запреты и отступ сохраняются; бриф и примеры заменяются (§импорт) |
| README.md, «Очередь хуков» | «`brief.txt` и `style_examples.json` загружаются в `presets`» | загружаются, но ни один модуль генерации их не читает (`prompt_builder.py:load_presets`) |
| `angles.json → word_rule`, `models.json → default_ratios/medium_cost_credits`, `guardrails.json → number_rule`, `brand.json → tokens`, `hooks.json → signal_manual` | выглядят как настройки | код их не читает; правило «scam, не spam» зашито в `prompt_builder.py:WORD_RULE_ANGLES` |

### `grids.json` — авторские рецепты инфографики

`{grids: [...]}`: G01/G02 approved; G03–G06 draft. Framework: routine_challenge, facts_collection, test_grid, decision_map, myths_facts, metaphor. Hook только из банка; CTA из авторского набора. Look: background/tile_style/palette/lighting/final_tile. 4–6 tiles: title ≤4 слова, 1–3 lines ≤9 слов каждая, dominant=true только у последней; последняя называет removal requests/re-check every 30 days. Icon/visual — staging, не поля copy. Валидатор в `concepts.py`, `concepts check` проверяет библиотеку и audit.

Grid-концепт содержит grid ID, единственный формат info_grid, согласованные hook_ids/personas/awareness/angle/status/dossier_angle. Он не требует обычных scene/emotion. Добавлены только H170/H171; у draft использованы существующие банковские хуки, поэтому исходные заголовки урока заменены.

Модель `grid`: gpt_image_2/2k/high/6,5; `chatgpt`: chatgpt_imagegen/0/billing=chatgpt_subscription. Эти профили opt-in, обычные default/alt и кап 60 не менялись.

## Round 3: default статик

`models.json → "static_default": "chatgpt"`: plan/pack/iterate/redo без --model используют подписку во всех статических форматах, включая info_grid. Профили не переименованы: default=nano_banana_pro (2 кр.), alt=gpt_image_2_5 (1,5 кр.), grid=gpt_image_2 (6,5 кр., 2k/high), chatgpt=chatgpt_imagegen (0 кр., billing=chatgpt_subscription). Старые батчи не изменяются. FACTORY_UNATTENDED=1 требует явный --model default/alt/grid.

## Референсы и видимый текст BRIEF-36

`assets/refs/registry.json` меняется командами `refs add`; копии RNNN.png/jpg/webp
хранят sha256, размеры, allowed_roles, source, note, added_at. Роли не расширяются при дедупликации.
`presets/guardrails.json → forbidden_visible` содержит запрещённые видимые приписки;
сопоставление не зависит от регистра и пунктуации. Явный disclosure=allow — исключение
только из этой проверки, остальные guardrails и copy_policy действуют.
Поля disclosure_fixed_labels, disclosure_copy_labels, disclosure_labels и disclosure_lines
сохраняют прежний текст для явного allow; обычные labels пусты.


### User-approved custom exposure pack (2026-10-06)

| Registry | Appended IDs | Contract |
|---|---|---|
| concepts.json | C23 | dossier A17 (possible exposure), P3 entry mindset, draft hypothesis; user approved copy/casting, not ad performance |
| hooks.json | H172 | exact modal exposure sentence; PA, identity_theft, character_text; no known-viewer-breach claim |
| scenes.json | S19 | home, smartphone, natural window light, beside-person text; no readable device text |
| emotions.json | mild_concern | slight worry, not alarmed, comfortable posture; frozen expression |
| personas.json | exposure_woman_75, exposure_man_75, exposure_woman_40_50, exposure_man_40_50 | exact V01–V04 casting intents; neutral styling; age is not a verified photographic fact |

`text_slots: [hook, cta]` is a validated registered concept projection, not an ad-hoc copy exception or mandatory-label bypass. The exact authored CTA `Take the free check with PersProtect.` is registered in `AUTHORED_CTAS`; existing copy/dossier guardrails remain unchanged. `fixed_controls` freezes known axes; `casting_presets` names four unique registered persona IDs; `studio_fixed` fixes this persona-only pack and its requested source/motion/music. `music_requirement` records the user-selected original source SHA and title; music-registry licensing remains a separate prerequisite. No cosmetic-axis restriction is imposed on other concepts. Provenance lives internally only; fiction is never represented as a customer testimonial.

`copy_approval` stores the exact user evidence and limited copy/casting scope. It changes card wording only; catalog status remains draft (untested hypothesis), never bypasses copy lint, card approval, sample review or pack permission.

The four dedicated casting personas carry `casting_hook_only: true`; H172 carries `casting_hook: true`. Generic legacy spreads/rerolls do not rotate them into unrelated hooks, and this opt-in category binding survives registry ID renames. Their P3 entry-mindset mapping is `dossier_hypothesis`, not membership in the generic buyer rotation: historical planner fixtures remain byte-identical. This preserves the pinned legacy spread prompt hash rather than updating its expectation.

## Scoped authored static contracts (C23–C26)

`casting_presets` still requires four unique registered persona IDs and an exact persona-axis four-pack; casting_hypothesis/dossier_hypothesis is not legacy buyer-pool membership. C25 role-aware pair presets carry adult_child and parent roles/age intents; S21's optional `hero_context` describes their shared ordinary moment without inventing service recovery. Legacy prompts without this field are unchanged.

`editorial_variants` is an ordered list of four semantic focuses aligned by position with four exact `hook_ids`; it does not duplicate registry IDs, so bijective ID-renaming audits remain meaningful. Allowed focuses are phone number, email, home address, combined personal profile; cosmetic/incomplete defaults refuse. The opt-in `editorial_contact_card` format requires this contract, has no portrait or mandatory disclosure label, and does not alter legacy alert-card honesty requirements. Source/model, exact values, scene/layout/brand and hook-bank usability remain guarded. Per-hook bank angle/awareness are recorded independently of the shared concept carrier angle; focus is checked against the registered hook even when a mutated prompt is rebuilt. Semantic focus is a nontext graphic instruction in the existing TEXT OVERLAY builder; only headline and CTA are visible copy. No separate generator, paid route or registry edits are introduced.



### Authored visual profile for the first revised pack

`brand.json.authored_visual_profiles.exposure_fullframe_serif` is the narrow C27 snapshot-bound design profile:
full-frame photograph, lower-left large high-contrast serif, separate bottom CTA strip. It does not change the global
Geist brand font or introduce a variation axis. The declared C27/S23 contract supports static and animated Studio
orders only; schema, fixed controls and rendered audit checks remain required. See [studio.md](studio.md) §C27.
# Профили разведки BRIEF-38

`visual_profiles.json`: 12 связок; поля id, label_ru, lesson_ref, formats, personas, scenes, style, archetype, emotions, vibe,
framing, text_side, text_density, composition_mode, typography. Последнее — одна строка для TYPOGRAPHY rev3 при brand=off.
`refs_map.json`: явная direction_to_angle русских metadata. Только «Картинка…»; видео, неизвестные direction и own-метаданные исключены.
Общие/несколько тем явно перечисляют направления. Longevity не является CPA/winner.
Новые S24–S31 в scenes.json: вход ночью, припаркованная машина, бесшовный фон (headshot-compatible), крыльцо, парк, офисный стол,
тумбочка ночью, почтовый ящик. profiles_only доступны через explore, старые сцены не изменены.
# Снимок 40b

`higgsfield-presets-2026-10-08.json` — реальные ID, имена, типы и имеющиеся описания из
Higgsfield get_presets, снятые Claude 08.10.2026. Источник — `HIGGSFIELD-FACTS-2026-10-08.json`.
Отсутствующие описания остаются null. Дополнительный `HIGGSFIELD-FACTS-execute_preset-2026-10-08.json`
подтверждает только входную схему Canvas: source_video + собственный config. План хранит снимок и SHA;
для остальных ID — needs_schema_snapshot. Формула цены за кадр не считается котировкой.
Применение заблокировано до подтверждения контрактов котировки/исполнения/результата, цена quote_required.
Mixed_media рестайлит видео; совместимость с image generation models не установлена. Это не `styles.json`.

**Волна 49 (урок 6, часть 2; примеры уроков).** `video/kling_prompt_guideline.md` — гайд промптов Kling из урока 6 (вложение страницы,
закреплён `kling_route.GUIDE_SHA256`); `video/kling-facts-2026-10-19.json` — схемы `kling3_0` и `kling_o3_image_reference`, снятые чтением;
`video/lesson6_examples.json` — кадры роликов-примеров урока 6 с SHA. В `surfaces.json` — 4 поверхности из примеров урока 5 (`frosted_cake`,
`wall_shadow`, `bed_sheet`, `chalkboard`, материалы `icing`, `cast_shadow`) и `lesson_examples` — все 33 картинки урока с файлом, SHA и
поверхностью; в `diagnostics.json` — `lesson_examples` (9 картинок урока 7 со стилем).

# Дополнение волны 52

`wall_text.json` — контракт wall of text: время чтения/скорость, длительности и fps, минимум шрифта и строки, четыре оформления,
SHA локальных шрифтов, непроверенные платформенные зоны, лимит пака 5. `max_decisions` и `soft_endings` пусты по умолчанию;
это не новый банк рекламного текста. См. [wall-text.md](wall-text.md).
В fix1: `align=center`, варианты `alignments=center|left`, кегль подбирается от максимума стиля до `min_font_px=46`;
`reading_wps=3` согласует максимум 45 слов с 10 строками на контрольном тексте. `contrast_percentile=0.1`,
`contrast_min=4.5`; `shadow.backdrop_opacity=0.42`, `backdrop_blur_px=24`; `editorial.hand_sentence_max_words=18`.
В fix2: `cta_imperatives`/`selling_patterns` задают запреты CTA; `ocr_min_exact=2` — минимум точных OCR-чтений и порог
повторённого конфликта, `ocr_line_padding_em=0.12` — поле DOM-строки, `ocr_edge_tolerance_px=2` — подтверждение края
для обрезанного токена. `font_measurement_tolerance_px=0.01` применяется только к измерению Chromium;
номинальный кегль общий для всего пака, минимум 46 px и скорость 3 слова/с сохранены.
В fix3: `cta_introducers` задаёт вводные слова призывов, включая simply/now/just/go/so/today.
Порог `ocr_min_exact=2` применяется к отклонениям одного вида на одной позиции после выравнивания токенов;
геометрическое исключение относится только к последнему слову при точном совпадении всех предыдущих.
Все пять OCR-преобразований сохранены; пакетная обработка и кэш не меняют правил проверки.
В fix4 тот же `ocr_min_exact=2` применяется также к избытку/недостаче каждого токена независимо от выравнивания.
Ошибка любой обязательной попытки или повреждённая структура ответа запрещает PASS области и запись в OCR-кэш.
Вводные CTA проверяются с начала фразы, а не после повествовательной запятой (`Neighbors meet, then go get coffee`).
`US residents` без `the`/точек считается первым лицом даже в начале предложения; страна — `the US`, `U.S.`, `US-based`.
Числовые настройки и список пяти преобразований в fix4 не менялись.
В fix5: `mobile_width=360` остаётся шириной DOM, новый `mobile_ocr_width=720` задаёт растр телефона с плотностью 2×.
`ocr_variant_families` объединяет original, пару x2/inv_x2 и пару binary_x2/binary_inv_x2 в три семьи.
Для подтверждённого отклонения (включая префикс без геометрии) нужны `ocr_min_exact` разных семей; с волны 54 точные чтения
тоже считаются по семьям, а замена — вместе с прочитанным словом. `ocr_workers=auto` запускает OCR по числу ядер, максимум 4 процесса; явно допустимы 1–4.
Ошибки процессов не дают PASS. Пороги, пять преобразований, скорость 3 слова/с и минимум 46 px сохранены.
`styles.editorial.hand_enabled=false` остаётся по умолчанию; фактические гарнитуры и рукописное начало сохраняются
из DOM и сверяются с текущим оформлением. Изменение пресета меняет SHA и требует нового пака/render/QA/verdict.


`broll.json` — умолчания B-roll-директора, модельные псевдонимы, камеры, формула риска, визуальная библия,
глобальные негативы и 14 конкретных сцен рабочего места. См. [broll.md](broll.md).

### `format_samples.json` — живой образец каждого формата (с 04.11.2026)

Файл, дата, кто смотрел, цена. Читает `catalog samples`. «нет записи» значит, что вердикта не нашли, а не что образец плох.

### `lesson_formats.json` — каталог форматов (с 02.11.2026)

Что завод умеет по урокам и как до этого дойти: слова для распознавания просьбы, точные команды, деньги, что нужно от Max, первый шаг для проверки. Читает `format_catalog.py`; см. [format-catalog.md](format-catalog.md). Новый урок = новая строка, иначе падает `tests/test_format_catalog_routes.py`.

### `explainer/` — шаблоны роликов-пояснений для посадки (с 30.10.2026)

`explainer/templates/<id>/` — шаблон ролика: `template.html` (сцены, нарисованные кодом; функции `load`, `render`, `probe`, `showPoster`),
`template.json` (назначение `landing`/`ad`, сцены по порядку, текст по умолчанию, нарисованный в кадре текст, голос, темп, форматы),
картинки. Сейчас один шаблон — `spam_calls` (посадка Google по спам-звонкам). Шрифты — общие `assets/fonts/Geist-Variable.woff2`
и `GeistMono-Variable.woff2`. Читает `explainer.py`, не `load_presets`; отпечаток пресетов он не меняет. Хеш файлов шаблона и шрифтов
записывается в партию при `explainer new`: правка шаблона не перерисует старые партии (отказ `template_changed`), нужна новая партия.
Как добавить шаблон — [explainer.md](explainer.md) «Новый шаблон».

## pain_matrix.json

Метод Max «боль × разные исполнения» (`factory.py matrix`): боли, рецепты сцен, банк фраз по боли, разные призывы. Плохому рецепту после вердикта Max ставить `status: rejected`. Подробно — [statics.md](statics.md).

## runneth_formats.json

Банк 113 форматов Runneth с живыми примерами, собирает `runneth_bank.py build`.

## format_concepts.json

Концепты «образец Runneth × наши направления, углы и хуки» для `factory.py matrix multiply`, подробно — [statics.md](statics.md).

## labels_standard.json

Принятые метки: Формат 39, Направление 7, Угол 36. Копия из AdRadar, менять только вместе с `docs/GLOSSARY.md`.

`reference.json` — настройки разбора референсов: модель зрения и лимиты, лишний список брендов, строка аудитории, возраст героя, общие правила промпта, объект вместо чужого товара по Направлению (`heroes`). `reference_card.md`, `reference_video.md` — точный текст просьбы к модели зрения и форма ответа; перечисления в них проверяет тест. `reference_adapt.md` — просьба перевести идею референса на наш продукт, только описание кадра. `reference_formats.json` — наша оценка видов библиотеки `alyshadotmd/visual-formats` для сервиса без физического товара: какие не подходят, какие требуют настоящего человека, какие рискованные. Читает `reference*.py`, не `load_presets`. Как устроен маршрут — [reference.md](reference.md).

## product_truth.json
| `meaning_chain.json` | Связка смысла креатива и проверки критика. |
| `proven_voice.json` | Что реально продало у нас: хуки, картинки и покупки; голос текстов. |
| `banner_copy.md` | Навык banner-copy от Max, дословно: как писать текст на баннере. |
| `banner_rules.json` | Лимиты слов, режимы A/B/C, типы хуков, мотивации, что считать имитацией. Читают `meaning.py` и задание модели. |
| `product_language.json` | Выражения и функции дословно с сайта и из Notion: основа текстов и адаптации образцов. |

База о продукте из досье для проверки смысла: что продукт делает и не делает, бесплатный шаг, аудитория, связка боли с проверкой почты.

## trend_ideas.json

Идеи новых креативов на согласование Max: откуда, почему, как оформим, черновик.

## podcast.json

Форматы урока 12 (`podcast`, `interview`, `talk_show`, `stage`, `selfie`): посадка, камеры, места; модели с пределами клипа и ценой; темп речи; запреты для промпта. Читает `podcast.py`, описание — [podcast.md](podcast.md).

## Разбор смысла

`meaning_cards.json` — карточки разбора образцов, `meaning_cases.json` — примеры «плохо, хорошо, почему», `meaning_defects.json` — названия ошибок смысла и способ правки, `meaning_decisions.json` — решения Max дословно, `meaning_read.md` — задание модели на чтение образца, `hot_questions.json` — живые вопросы по матрице с источниками. `meaning_chains.json` — подводка к предложению из брифов CP. Подробно: [meaning.md](meaning.md).
