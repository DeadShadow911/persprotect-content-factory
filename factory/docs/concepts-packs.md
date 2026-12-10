# Концепты, оси, пачки, хуки, формулы

## Исполнение статики: test и showcase (41)

`pack --mode showcase` — N исполнений одного утверждённого текста и направления. Каждая пара различается минимум тремя осями:
`format`, `text_layout`, `render_style`, `typography`, `scene`, `persona`. Для пары полностью локальных карточек герой и сцена
не считаются визуальными отличиями. `presets/static_execution.json` задаёт расстояние и квоту минимум одного неопробованного формата.
Дистанция учитывает только эффективные оси: неисполняемый стиль, отсутствующий текстовый слой или FD-копия прежнего исполнения не дают
отличия. В локальном тесте `render_style` каждый вариант меняет CSS; фотографические стили доступны только форматам с платой.
Новизна считается по отпечатку зон, шаблона, слотов и семейства, а не по номеру формата.
Зафиксированные через `--change` оси сохраняются; при невозможности выполнить разнообразие — отказ, а не скрытая подмена.
`--mode test` сохраняет однофакторные A/B. Для F-форматов размер >1 требует одну `--vary`; хук/CTA заморожены.

```powershell
python factory.py pack --concept C27 --mode showcase --size 8
python factory.py pack options C27 --mode showcase --axis text_layout --all
python factory.py pack --concept C27 --mode test --change format=F43 --vary render_style --size 4
python factory.py plan --explore --n 12 --text-layout bottom_band --typography mono --no-refs
```

`text_layout` — 16 раскладок L1 (COMPOSITION); `typography` — 8 профилей локального шрифта (TYPOGRAPHY);
`render_style` — стиль сцены (LIGHTING AND RENDER), включая 11 новых приёмов уроков.
У C23–C27 сохранён точный исходный рекламный текст; `visual_variants` описывает варианты исполнения отдельно от прежнего списка героев.
Сцены вне дома доступны при соответствии направлению, состоянию героя и предмету хука. Старые паки и промпты ревизий 1–3 без новых осей сохранены.
Аудит включает `execution_coverage` для новых осей: кандидаты, валидность снимка, атрибуция разделов и русские подписи.
Режим показа не является доказательством победы концепта и не даёт разрешения на закупку.

## Визуальные профили и ревизия 3

visual_profiles.json содержит 12 совместимых связок существующих осей; profiles — не новые независимые оси pack. Однофакторный pack
прежний. Casting-only персоны исключены; dossier-предпочтение мягкое, ограничения пола/смысла хука/сцены и текстовые ворота сохраняются.
Rev3 — отдельный renderer с QUALITY и TEXT_NEGATIVE rev2. При brand=off TYPOGRAPHY профиля **заменяет** стандартную директиву шрифта;
конфликтующий UI system-font удаляется только в rev3. При brand=on типографика профиля неактивна. Камера/свет — LIGHTING AND RENDER
стиля; палитра — стиль/типографика. Новых camera/palette нет. Текст — в пустой зоне, не на лице/руках/пёстром фоне; hook → sub → CTA,
explainer с существующими буллетами; соцреклама, не постер. Rev1/2 защищены полными golden текстами и SHA; родитель/заказ не повышаются сами.
controlled — без layout-ref, framing/text_side активны. layout_ref — COMPOSITION задаёт референс, framing/text_side неактивны,
исключены из оракула/diversity. Только metadata.format «Картинка…», direction по refs_map.json, уникальные refs; нехватка → controlled
с причиной. stylized.render_prompt перекрывает style: style не считается действующим, effective_render=archetype:stylized.
concepts check/audit проверяют все профили, включая layout_ref. Разнообразие осей — диагностика, не художественная или рекламная оценка.

Управляемая генерация статики: **концепт** (законченная гипотеза из `presets/concepts.json`) → **база** (одна картинка по умолчанию)
→ **однофакторные вариации** (меняется ровно одна ось относительно базы). Планирование бесплатно и офлайн; деньги списываются только
на `gen` (или у MCP-исполнителя); `redo`, `iterate`, `pack` только планируют (см. [statics.md](statics.md), [money-and-safety.md](money-and-safety.md)).

Все команды — из папки `factory/`: `python factory.py …` (из корня проекта — `python factory/factory.py …`).
На Windows: `PYTHONIOENCODING=utf-8` или `python -X utf8`. Пути `--out`/`--state` по умолчанию — `factory/out` и `factory/state`.

## Что хочет пользователь → какая команда

| Пользователь хочет | Команда | Деньги | Что пишет на диск |
|---|---|---|---|
| Узнать, какие есть концепты | `python factory.py concepts list` | нет | ничего |
| Посмотреть концепт и его базовый промпт | `python factory.py concepts show C03` | нет | ничего |
| «Что можно менять у C01?» | `python factory.py pack options C01 --json` | нет | ничего |
| Пачку 4 картинок по концепту (чат, 95 % случаев) | `python factory.py pack --concept C01 --size 4 --vary emotion --change brand=on --model alt` | нет (план) | `out/<batch>/batch.json` |
| Пачку, где каждая вариация меняет своё | `python factory.py pack --concept C01 --mix hook,scene,formula --change brand=on --model alt` | нет (план) | `out/<batch>/batch.json` |
| Сгенерировать спланированную пачку | `python factory.py gen --batch <dir> --confirm-credits N` | **да** | журнал, PNG, реестр, галерея |
| Показать результат альбомом | `python factory.py album --batch <dir> --json` | нет | ничего |
| Поставить вердикт человека | `python factory.py verdict --batch <dir> --id <id> --v rework --more "emotion=calm"` | нет | `verdicts.json`, реестр, `approved.txt`, галерея, csv |
| «Ещё таких, но …» без изменения вердикта | `python factory.py pack like <id> --batch <dir> --change emotion=calm` | нет (план) | новый `batch.json` |
| Сложный план: несколько концептов, эксперименты A/B | `python factory.py plan --concepts C01,C02 …` / `plan --from-file plan.json` | нет (план) | `out/<batch>/batch.json` |
| Продвинутая итерация с явными компаньонами C01 | `python factory.py iterate --from AIF_031_v1_1x1 --change emotion=calm scene=S02` | нет (план) | `out/<batch>/batch.json` |
| Очередь хуков (что продаёт, что сезонное) | `python factory.py hooks rank --angle spam_calls` | нет | ничего |
| Проверить библиотеку концептов после правки пресетов | `python factory.py concepts check` | нет | ничего |

Коды выхода во всех командах завода: **0** ок · **2** гейт копии/аудита (бренд, число, линтер досье, семантический аудит) ·
**3** аргументы или честный отказ (несовместимо, дубль, кап кредитов) · **4** блокировка/результаты/файлы (`--more` и `verdict` тоже отдают 4).

---

## 1. Концепт как сущность

Концепт — запись в `presets/concepts.json → concepts[]`. Сейчас 14 концептов: C01–C05, C07–C15 (C06 нет).
C01 и C02 — `approved` (угол досье A1), остальные — `draft`. C13–C15 (BRIEF-30) — черновики текста ревью REVIEW-30 для статик
с точным текстом: C13 досье-карточка A15, C14 сообщение A04 `message`, C15 чек-лист A16 ([anim.md](anim.md) §5.11).

### Поля концепта

| Поле | Обязательно | Что значит | Где влияет |
|---|---|---|---|
| `id` | да | `C01`… уникальный | везде; `--concept`, `concept_ref` у items |
| `name` | — | название для людей | `concepts list`, `capabilities` |
| `dossier_angle` | да | угол досье: только `A1, A2, A4, A5, A8, A10, A11, A16, A19, A20, A22, A23, S10.5` (A16 и A23 — с BRIEF-30: «How did that caller know your name?», «After the near-miss») | валидация; определяет допустимый `status` |
| `angle` | да | направление продукта из `angles.json` (`spam_calls`, `data_brokers`, …) | копия (обещание, боли, proof points), выбор сцен и хуков |
| `formula` | да | задуманная формула: `PAS`, `BAB`, `FAB`, `HSO`, `contrast` | `formula` у items; в `pack` база по умолчанию собирается по ней (см. §5) |
| `trigger_stack` | да | триггеры из фиксированного набора: Relatability, Curiosity, Contrast, Immediate Relief, Situational, Control, Authority, Validation, Convenience | только валидация (в промпт не идёт) |
| `emotion` | да | эмоция базы из `emotions.json` | HERO; для форматов без человека не используется |
| `emotion_arc` | да | дуга эмоций (до → после), ids из `emotions.json` | порядок кандидатов оси `emotion` |
| `scene` | да | сцена базы из `scenes.json` | ENVIRONMENT/COMPOSITION |
| `alt_scenes` | да | запасные сцены | первые кандидаты оси `scene` |
| `scene_by_format` | — | `{формат: сцена}` — своя сцена для формата (например, `meme_text: S16`) | база этого формата |
| `hook_ids` | да, непусто | хуки банка (`H…`) этого концепта; первый подходящий формату = хук базы | `plan --concept` перебирает именно их; `pack` берёт хуки шире — из всего банка |
| `hook_scenes` | да (может быть `{}`) | `{hook_id: scene_id}` — хук «прибит» к сцене | при таком хуке `--vary scene`/`--change scene` — отказ |
| `personas` | да, непусто | теги досье `P1…P4` | какие персоны допустимы (`personas.json → dossier`) |
| `formats` | да, непусто | форматы из `formats.json`; **первый = формат базы** | база, кандидаты оси `format` |
| `awareness` | да | один уровень `UA`/`PA`/`SA`/`PrA` | подзаголовок и CTA; хук должен быть написан для этого уровня |
| `status` | да | `approved` / `draft` | см. ниже |
| `source`, `note` | — | откуда концепт | только для людей |
| `story`, `sub`, `chat` | — | авторский текст концепта (история / подзаголовок / 3 реплики чата) | копия базы без формулы в форматах со слотом story/sub/чат |
| `cta` | — | авторский CTA; только один из `Take the free check`, `Check your email free`, `See your real result first`, `Try it, 30-day money-back` | заменяет CTA уровня осведомлённости в копии базы (BRIEF-30) |
| `copy_labels` | — | дополнительные honesty-лейблы: только `Illustrative example`/`Dramatization`; добавляются, обязательные не заменяют | лейблы копии; нужны шаблонам A15/A16/`message` |
| `scene_angle_adaptation` | — | `{target_angle, reason}`: только у draft-концепта, только для его базовой сцены и только пока в библиотеке нет сцены с этим направлением (C14 `fake_sites` на S04) | валидация сцены; отпадает сама, когда появится сцена направления |
| `static_formula_roles` | для формул | строки ролей формулы (`problem`, `pain`, `before`, `story`…), переопределяют роли направления; с BRIEF-30 и роли вне формулы для anim — `item_0..item_2` (A16), `sender`/`message` (A04 `message`) | текст при реализованной формуле (§5); anim-шаблоны |
| `static_formula_story_roles` | для формул | роли от первого лица для `story_note` и `text_density=story` | то же |
| `static_formula_source` | — | откуда роли | пишется в `_source` формулы |

Отдельный блок `presets/concepts.json → hook_meta` — `{hook_id: {"cast": "male|female|neutral", "subject": "<тема>"}}` для **всех** хуков банка
(сейчас 169: 155 `general`, остальные — `morning`, `blocker_source`, `paperwork`, `romance`, `dnc`, `identity`, `missed_call`, `move`, `recurrence`).
Хук с `subject` ≠ `general` совместим только со сценой того же `subject`; хук с `cast: male` — только с героем-мужчиной.

### approved vs draft

- Код **не различает** их при планировании: `pack`, `plan`, `iterate` одинаково принимают draft-концепты.
- Валидация жёсткая: `status` обязан быть `approved` **только** при `dossier_angle: "A1"` и `draft` при любом другом.
  Поставить `approved` концепту C03 правкой JSON нельзя — сломается вся библиотека (`Invalid concept library: C03: status must be draft except A1`,
  код 3 у `pack`/`plan --concept`). Повышение статуса — задача разработки (правило в `concepts.py:validate_concepts`).
- `concepts list` и `capabilities` показывают статус. Правило для чата (HERMES): называя draft-концепт, говорить Max, что он draft.

### Команды

```sh
python factory.py concepts list              # таблица: id, status, угол досье, angle, formula, сцена, эмоция, число хуков, signal первого хука, имя
python factory.py concepts list --json       # карточки целиком + n_hooks, best_hook_signal
python factory.py concepts show C03          # JSON карточки + промпт базы (первый формат, первый подходящий хук)
python factory.py concepts check             # для каждого концепта × формата: план базы + гардрейлы + линтер, затем полный аудит и подсказки переходов
python factory.py concepts audit [--json]    # только семантический аудит (§7)
```

| Команда | Код 0 | Код 2 | Код 3 |
|---|---|---|---|
| `list` | всегда | — | — |
| `show` | ок | — | библиотека невалидна (ошибки в stderr) / `Unknown concept` |
| `check` | все OK и 0 конфликтов | блок линтера/гардрейла или конфликт аудита | библиотека невалидна |
| `audit` | 0 конфликтов | есть конфликты | — |

`concepts check` печатает: строку `C01     character_text     OK` на каждую пару концепт × формат, затем
`audit: 2804 items, 2079 pairs, 0 conflicts`, счётчики по 51 правилу, по концептам и осям, покрытие
(`coverage C11 character_text hook: 3 / 3; explicit 120 / 120; repairs 0`), `formula coverage: 515 / 515; accepted 302; refused 213`,
и подсказки переходов: `transition C01 emotion: one-axis ['annoyed', …]` + для недоступных значений готовый набор
`emotion=relieved: --vary hook --n 1 --change scene=S02 --change emotion=relieved` (флаги для `plan --concept`). Время ≈ 8 с.

Код: `concepts.py:validate_concepts, load_concepts, concept_slots`, `factory.py:cmd_concepts`, `prompt_builder.py:load_presets` (разбор `hook_meta`).

---

## 2. Оси планирования

`PLANNING_AXES` = 13 исторических осей `AXES` + `formula`:
`hook`, `persona`, `style`, `scene`, `emotion`, `format`, `ratio`, `archetype`, `text_density`, `text_side`, `framing`, `vibe`, `brand`, `formula`.
Значение оси задаётся `--change axis=value` (база) или перебирается `--vary axis` / `--mix a,b,c`. `--change axis=none` сбрасывает ось в «не задано».

| Ось | Значения (откуда) | Что меняет в промпте | Совместимость и типовые отказы |
|---|---|---|---|
| `hook` | id хука банка `H…` (`hooks.json`, только `use: true`); в `--change` — **только id**, не текст | только TEXT OVERLAY (заголовок; подзаголовок может пересобраться под хук) | тот же `angle`, что у концепта; уровень `awareness` концепта есть у хука (по умолчанию `PA`); `allowed_formats`; теги персон хука; `subject`/`cast` из `hook_meta` против сцены и героя; `hook_scenes`; слово «free» в хуке — отказ (`Free wording is permitted only in the CTA string`); цифры хука вне proof points при реализованной формуле — `Copy violates guardrails (number:3)` |
| `persona` | ключ `personas.json` (`woman_55`, `grandpa_68`…) | HERO (`look_neutral`), TYPOGRAPHY | только форматы с человеком; тег досье персоны ∈ `personas` концепта; персона под теги хука; сцена `hero+granddaughter` — только персонам с таким `casts` |
| `style` | ключ `styles.json` | LIGHTING AND RENDER (+ иллюстрированные варианты сцены при не-фото) | формат с человеком: `formats.json → concept_styles` (+ `flat_illustration` всегда); без человека — не портретные (`iphone_ugc`, `editorial` нельзя); `flash_lit`, `cinematic`, `vintage_film`, `studio` — только `character_text`/`ugc_selfie`. **Модель не меняется**: static_default=chatgpt, либо явно выбранный профиль |
| `scene` | ключ `scenes.json` `S01…S18` | ENVIRONMENT, COMPOSITION, HERO; у `before_after` — панели и подписи | `angle` концепта ∈ `scene.angles`; `person: required/none` против формата; `before_after` требует `panels`; `time_state` сцены против `arc_role` эмоции (`Scene S11 time_state=before conflicts with emotion relieved arc_role=after`); copy-only форматы отвергают сцены с телефоном/ноутбуком; `subject` хука; прибитая сцена хука |
| `emotion` | ключ `emotions.json` (+ алиасы `ashamed but composed` → `ashamed_but_composed`) | HERO (лицо, поза, контекст до/после) | только форматы с человеком (`persona and emotion are not applicable to no-person formats`); `arc_role` против сцены; против `arc_roles` архетипа |
| `format` | ключ `formats.json` | почти всё: копия пересобирается (не замораживается), композиция, типографика | ratio, стиль, персона/эмоция должны подходить — поэтому смена формата обычно идёт с компаньонами (`--change format=ugc_selfie --change ratio=9:16`) |
| `ratio` | `1:1`, `9:16`, `4:5` (`models.json → ratios`) ∩ `formats.json → ratios` | COMPOSITION («1:1 frame»), лимит слов | `Ratio 1:1 incompatible with format story_note` |
| `archetype` | `archetypes.json`: `peer` (по умолчанию), `aspirational`, `expert`, `striking`, `object`, `stylized` | HERO (+ LIGHTING для `stylized`) | `person: required` — нужен формат с человеком; `object` (`person: none`) — только формат и сцена без человека; `aspirational`/`expert` — только эмоции `after`/`either` (`Archetype conflicts with emotion arc_role`); `stylized` — иллюстрация |
| `text_density` | `hook`, `hook_sub`, `hook_sub_cta`, `explainer`, `story` | TEXT OVERLAY (набор слотов), COMPOSITION, TYPOGRAPHY | значение ∈ `formats.json → concept_text_densities` (`Text density incompatible with format slots`); `explainer`/`story` **всегда** GPT Image (`model_reason: text_density=…`); с реализованной формулой `hook`/`hook_sub` — отказ (роли не помещаются); лимит слов |
| `text_side` | `left`, `right`, `top`, `bottom` | COMPOSITION (отдельный «controlled» макет, негативное пространство) | только форматы с человеком |
| `framing` | `headshot`, `half_body`, `full_body` | COMPOSITION | только с человеком; `ugc_selfie` без `full_body`; `headshot` — только сцены с `headshot_compatible: true` и без рук/стола/кружки в кадре |
| `vibe` | `vibes.json`: `african_american`, `east_asian`, `latino`, `european`, `south_asian`, `mixed` | HERO + «Synthetic adult face with no celebrity likeness.» | только с человеком |
| `brand` | `on` / `off` (по умолчанию `off`) | TYPOGRAPHY → шрифт Geist, палитра и кнопка из `brand.json`; включает «controlled» ветку промпта, поэтому затрагивает все секции | — |
| `formula` | `PAS`, `BAB`, `FAB`, `HSO`, `contrast` | **только** TEXT OVERLAY (модель обязана совпадать) | роли формулы должны быть написаны (`static_formula_roles`) и поместиться в формат (§5) |

### Неочевидные правила

- **Бренд включается сам — но только в `plan`/`iterate`.** Если `--vary` или `--change` касаются `archetype`, `text_density`, `text_side`,
  `framing`, `vibe`, урочного стиля (`flash_lit`…`studio`) или идёт `--vary style` на `character_text`/`ugc_selfie`, а `brand` явно не задан —
  база получает `brand=on`. В `pack` этого нет: альтернативы всегда держат `brand` базы, поэтому `pack --vary text_side` от базы с `brand=off`
  отказывает (`Cannot vary text_side: 0 valid alternatives … attribution_truth`). Решение: `--change brand=on`.
- **Модель для новых статик** — static_default=chatgpt для всех стилей и плотностей. Явные --model default/alt/grid выбирают Higgsfield. Профиль не меняется автоматически из-за плотности; несовместимая плотность блокируется QA. Для изоляции формулы при продолжении старого Higgsfield-плана укажите его профиль явно.
- **Лимит слов на картинке** (controlled-ветка и формулы): 1:1 — 60, 9:16 — 75, 4:5 — 65 (`WORD_BUDGETS`). Превышение — пропуск значения
  (`overlay exceeds 60 word budget; use --change text_density=hook_sub`).
- **Вариация, не меняющая промпт, не выпускается** (`the change does not alter the prompt`) — кредиты не тратятся на дубль.
- Кандидаты оси в `plan --concept` (`_candidates`) — из концепта: хуки — `hook_ids`; персоны — по тегам; сцены — `scene`, `alt_scenes`, затем все сцены направления;
  эмоции — `emotion`, `emotion_arc`, затем все. В `pack` и `pack options` (`explicit_candidates`) — **все** значения таблицы (хуки — весь usable-банк).

Код: `concepts.py:PLANNING_AXES, _valid, _new_valid, _candidates, explicit_candidates, _slots, resolve_snapshot`, `prompt_builder.py:build_concept_prompt`,
`concepts.py:SECTION_AXES` (какая ось какие секции имеет право менять).

---

## 3. Пачки (`pack`) — основной сценарий чата

Пачка = один batch: картинка 1 — **база**, 2…N — **однофакторные вариации** относительно базы. Max выбирает, **какая ось** меняется;
конкретные значения вариаций выбирает завод (первые допустимые). Нужен конкретный набор значений — `plan --from-file` (§4).

### 3.1 `pack options` — меню изменений (бесплатно, ничего не пишет)

```sh
python factory.py pack options C01                     # текст: по каждой оси текущее значение, top-5, отказы с причинами
python factory.py pack options C01 --json              # то же для кнопок
python factory.py pack options C01 --axis hook --all   # полный список одной оси
```

JSON: `{"concept": "C01", "elements": [ … ]}`, по элементу на каждую из 14 осей:

| Ключ | Что |
|---|---|
| `axis`, `label_ru` | ось и русское имя («эмоция», «объём текста»…) |
| `current` | `{id, label_ru[, text]}` — значение базы (`None` → «Не задано») |
| `changeable` | есть ли хоть одна альтернатива |
| `needs_paid_image` | всегда `true`: любое изменение = новая платная картинка |
| `alternatives` | все допустимые: `{id, label_ru[, text], change, companion_changes}` |
| `top`, `more_count` | первые 5 альтернатив и сколько ещё (для кнопок) |
| `refused` | недоступные: `{id, label_ru, reason}` — причину пересказывать Max |

- `change` — **точный набор** для `--change`. Если значение доступно только вместе с другими (`aspirational` → нужна эмоция `determined` и `brand=on`),
  эти добавки лежат в `companion_changes` («вместе с эмоцией: решительная, брендом: Включён»). Такой набор задаёт **новую базу**, а не однофакторный эксперимент.
- Сортировка: хуки — по очереди планировщика (winner → proven → promising → сезонные → …); остальные — сначала без компаньонов, затем по предпочтениям концепта.
- Меню всегда строится **от базы концепта по умолчанию** (`brand=off`, первый формат, первое подходящее соотношение из 1:1/9:16/4:5);
  `--change` и `--ratios` в `pack options` игнорируются. Поэтому в `change` для не-бренд осей стоит `brand=off`. Если пачка строится с `--change brand=on`,
  не копируйте `brand=off` из меню — замените на `brand=on`.
- `--axis`/`--all` работают только с `options` (иначе код 3).

### 3.2 `pack --concept` — план пачки (бесплатно, пишет `out/<batch>/batch.json`)

```sh
python factory.py pack --concept C01 --change brand=on --model alt                         # 4 картинки, mix по умолчанию (печатается: default mix: hook,emotion,formula)
python factory.py pack --concept C01 --size 4 --vary emotion --change brand=on --model alt # все вариации меняют эмоцию
python factory.py pack --concept C01 --mix hook,scene,formula --change brand=on --model alt
python factory.py pack --concept C05 --ratios 9:16 --model alt                              # у C05 первый формат chat_screenshot: 1:1 нет
python factory.py pack --concept C01 --vary text_side --change brand=on --model alt --rebase
```

| Флаг | По умолчанию | Смысл |
|---|---|---|
| `--concept C01` | — | концепт (обязателен) |
| `--size N` | 4 | 2…6; рекомендовано 3–4 (иначе предупреждение). 7+ → код 3 |
| `--vary <ось>` | — | все N−1 вариаций меняют одну ось (разные значения) |
| `--mix a,b,c` | — | ровно N−1 **разных** осей, по одной на вариацию (иначе код 3). `--vary` и `--mix` взаимоисключающие |
| (ни того, ни другого) | — | mix по умолчанию: из `hook`, `emotion` (или `scene` без человека), `formula`, `scene`, `style`, `persona`, `ratio`, … — первые N−1 осей с альтернативами |
| `--change axis=value …` | — | задаёт **базу** (хуки — по id); можно повторять или перечислять |
| `--model default\|alt` | стиль решает | `alt` = `gpt_image_2_5` (1,5 кр.), `default` = `nano_banana_pro` (2 кр.). В чате — всегда `alt` |
| `--ratios` | `1:1` | соотношение базы (первое подходящее формату). Ось `ratio` всё равно перебирает все 1:1/9:16/4:5 |
| `--max-credits N` | 60 (`models.json`) | кап на пачку. Без решения Max не передавать |
| `--rebase` | — | база уже есть, но брак: добавить в пачку платный повтор базы |
| `--out`, `--state` | `factory/out`, `factory/state` | рабочие папки |

Что делает (`cmd_pack`):
1. Валидирует библиотеку концептов; строит базу: концепт → `--change` → **попытка собрать формулу концепта** (если без конфликтов аудита —
   база с `formula_status: implemented`, см. §5).
2. Для выбранных осей берёт первые допустимые альтернативы. Хуки — по `rank_hooks`, как `top` меню:
   winner → proven → promising → seasonal → …; остальные оси сохраняют прежний порядок.
3. Под блокировками `out/` и `state/`: нумерует (`next_concept_number`), ищет **точно такой же промпт базы** во всех `out/*/batch.json`.
4. Атрибуция: база — `experiment: "base"`, `kind: "base"`, `changed: {}`; вариации — `experiment: "<ось>-<i>"`, `base_ref: <id базы>`,
   `changed: {ось: [было, стало]}`, `locked: [остальные оси]`, `vary: <ось>`. Если у вариации изменилось больше одной оси —
   `Pack attribution has more than one factor` (код 2). Дополнительно сверяется, что изменились только секции промпта, принадлежащие оси
   (хук → только TEXT OVERLAY; формула → только TEXT OVERLAY и та же модель).
5. Гейты: семантический аудит каждого item (`Semantic audit blocked: …`, код 2), линтер досье (`Dossier compliance lint blocked: …`, код 2),
   дубль уже спланированного промпта (`Prompt already planned as AIF_…; duplicate refused`, код 3), кап кредитов (код 3).
6. Пишет `out/AIF-YYYYMMDD-NNN/batch.json` с блоком `pack: {concept, size, axes[, base_ref, base_batch, base_ready, base_status]}`. Реестр не трогает.
   Печать: `AIF-20261004-001: 4 items, ~6.0 credits -> …\batch.json`.

**Переиспользование базы.** Если промпт базы уже есть в любом batch папки `--out`, новой платной базы нет: печатается
`AIF_001_v1_1x1: база (уже есть), без новой платной картинки`, в `items` только N−1 вариаций (индексы с 0), `pack.base_ref/base_batch`
указывают на исходник. Цена и `--confirm-credits` считают только новые items (C01, size 4: 4,5 кр. на `alt` вместо 6).
- Совпадение ищется по **спланированным** batch. `base_ready=true` только если запись реестра есть, `status=completed`,
  `batch_id` совпадает с исходным батчем и `base_issues` пуст. Это готовность базы по реестру на момент плана, не одобрение экспорта.
  При `false` stderr: `база AIF_… спланирована в AIF-…, но не готова (not ingested): сгенерируйте её батч (своя кнопка) или --rebase`.
  Код остаётся 0; цена включает только новые items. `show` перепроверяет реестр и печатает отдельную строку базы,
  `album` подписывает неготовую базу «база (не готова)», сохраняя причину блока. Для исходного `gen` нужна своя кнопка.
- `--rebase` добавляет повтор базы тем же промптом: новый `v` того же концепта, `reroll: true`, `same_prompt: true`, `parent_id` = старая база;
  вариации привязываются к новой базе. Исходные batch/журнал/реестр не переписываются.
- Повтор той же пачки целиком отвергается как дубль (`Prompt already planned …`, код 3) — выбирайте другую ось или `--change`.

**Нумерация.** Номер концепта `AIF_NNN` выдаётся на тройку (направление, формат, хук): вариации хука получают новый номер, остальные — `v2`, `v3`… того же.
При переиспользованной базе вариации получают свежий номер, и `v1` у него может отсутствовать — это нормально.

**Отказы `pack` и что сказать Max** (все — код 3, кроме отмеченных):

| Сообщение | Значит | Что предложить |
|---|---|---|
| `Cannot vary persona: 1 valid alternatives, need 3; Persona incompatible with hook or concept; nearest alternative: --vary scene` | у оси меньше значений, чем вариаций | меньший `--size`, другую ось (подсказка `nearest alternative`) или `--mix` |
| `Cannot vary text_side: 0 valid alternatives … attribution_truth; repair: --change text_side=left` | ось из урочных требует бренд | `--change brand=on` |
| `No requested ratio fits chat_screenshot` | первый формат концепта не умеет `--ratios` | `--ratios 9:16` (или 4:5) |
| `--mix requires size-1 distinct known axes` | число осей ≠ size−1 | поправить список |
| `--size must be 2..6 (recommended 3–4)` | размер вне диапазона | 3–4 |
| `Prompt already planned as …; duplicate refused` | такой креатив уже спланирован | другая ось / база |
| `Not enough valid axes for this pack; lower --size` | mix по умолчанию не набрался | меньший size |
| `Batch would cost ~X credits, above the cap of 60` | кап | меньше картинок; кап поднимает только Max |
| `Semantic audit blocked` / `Dossier compliance lint blocked` (код 2) | гейт копии или аудита | пересказать правило, выбрать другое значение; пресеты не править |

Код: `pack.py:cmd_pack, menu, base_slot, alternatives, menu_alternatives, rank_options, refusal, base_issues`, `factory.py:attribute_experiments,
reserve_iterations, planned_batches, next_concept_number`, `concepts.py:attribution_flags, conflict_flags`.

### 3.3 От плана до вердикта: кнопка «Сгенерить (N кр.)»

1. `python factory.py show --batch <dir>` → по строке на item: `[ 1] AIF_001_v2_1x1 spam_calls/character_text/woman_55/iphone_ugc PA gpt_image_2_5 1:1 1.5cr variation`,
   хук и строка концепта (`concept C01 · PAS (implemented) · scene S11 · annoyed · variation (emotion) · exp emotion-2 vs AIF_001_v1_1x1`),
   флаги риска после `⚠` (`profanity`, `self_deprecating_tone`, `personal_attributes`). Max это пересказывается коротко: «1 база · 2 эмоция: раздражённая …», цена.
2. Hermes показывает кнопки «Сгенерить (N кр.)» / «Изменить» / «Отмена». **N = ceil(`est_credits` из batch.json)** — только новые items пачки.
   Одна кнопка = одна пачка; согласие на другую пачку не переносится.
3. После нажатия: `python factory.py gen --batch <dir> --confirm-credits N`. `gen` откажет, если N ≠ ceil(оценки), если свежая котировка
   выше N, если модель не `nano_banana_pro`/`gpt_image_2_5`, и **перепроверит линтер и семантический аудит по текущим пресетам**:
   если пресеты меняли после плана, промпт не совпадёт со снимком (`lint/audit blocked: … effective_snapshot_truth`, код 2) — пачку надо
   перепланировать. Таймаут ожидания — не ошибка: повторить `gen` или `status`. Подробно — [statics.md](statics.md), [money-and-safety.md](money-and-safety.md).
4. `album` → `verdict` (ниже).

### 3.4 `album` — что показать (бесплатно, ничего не пишет)

```sh
python factory.py album --batch out/AIF-20261004-002 --json
```

`{"batch_id", "items": [...], "blocked": [...]}`; запись: `id`, `path` (абсолютный PNG или `null`), `caption_ru` (≤120 символов:
«база», «база (уже есть)», «база (не готова)», «эмоция: раздражённая», «сцена: Телефон экраном вниз на рассвете»), `text_check` (`pass`/`fail`/`unavailable`),
`blocked_reason`. Переиспользованная база идёт первой и проверяется по своему исходному batch и журналу.
Причины блока: задание заблокировано/спорное, конфликт источников, `missing or stale job binding` (не сгенерировано или устарело),
статус не `completed`, нет безопасного PNG, QA (`text_fail`, `image_error`, `ratio_mismatch`, `not_verified`, `no_file`), битый PNG.
В Telegram — по строке `MEDIA:<path>` на каждый item из `items`; `blocked` перечислить с причиной и разобрать по развилке
([troubleshooting.md](troubleshooting.md)): `redo` чинит только `text_fail`/`image_error`; ошибка скачивания — повторный `ingest`;
`missing or stale job binding` — `status` (часто это ещё не сгенерированная переиспользованная база); остальное — новый `pack`.
Текстовый режим без `--json`: `id | подпись | путь | text_check=…` и `BLOCKED id: причина`. Код 4 — если исходная база пропала.

Код: `pack.py:album, cmd_album, caption, referenced_base`, `outputs.py:_qa`.

### 3.5 `verdict` — вердикт одной картинки и «ещё таких, но …»

```sh
python factory.py verdict --batch <dir> --id AIF_002_v1_1x1 --v approve --reviewer max
python factory.py verdict --batch <dir> --id AIF_002_v1_1x1 --v rework --reason "другая эмоция" --more "emotion=calm"
```

- `--v approve|reject|rework`, `--reason`, `--reviewer` (по умолчанию `max`). Пишет `verdicts.json` батча (`{v, job, reason, reviewer, at}`),
  реестр, `approved.txt`, пересобирает галерею и csv. Вердикт привязан к текущему `job_id`: без готового и принятого (`ingest`) результата —
  `premature, blocked or stale job binding` (код 4).
- Id переиспользованной базы можно передать с новой пачкой — вердикт запишется в исходный batch базы.
- **«Ещё таких, но …»**: `python factory.py pack like AIF_002_v1_1x1 --batch <dir> --change emotion=calm`.
  Бесплатно пишет только новый `batch.json`, без вердикта. База — все `PLANNING_AXES` из `effective_snapshot` выбранного item,
  поверх них — `--change`. Одна несовместимая замена автоматически получает ремонт через `transition_changes`:
  для C01 `emotion=calm` добавит `scene=S02` и напечатает `companion changes: scene=S02`.
  `--size` (4), `--vary`/`--mix`, `--model`, `--ratios`, `--rebase`, `--max-credits`, `--json` работают как у `pack`.
  По умолчанию модель и ratio родителя; ID переиспользованной базы разрешается через её исходный batch.
  Все гейты атрибуции, копии, дедупликации и капа сохраняются. Без snapshot/concept_ref — код 3, подсказка `iterate --from <id> …`.
  `--more` нужен, когда человек сам поставил rework.
- `--more "axis=value …"` — только с `--v rework` (иначе `--more requires --v rework`, код 4). Ничего не планирует, а печатает
  `follow-up: python factory/factory.py pack like <id> --batch <dir> --size 4 --change emotion=calm --out … --state …`.
  Обе команды используют общий resolver настроек и ремонта. Для старых картинок без снимка — `iterate --from <id> --n 4 --vary hook --change …`.
  Команда печатается для корня проекта (`factory/factory.py`). План бесплатен; генерация новой пачки требует новой кнопки.

Код: `outputs.py:cmd_verdict`, `pack.py:followup_command`.

---

## 4. `plan` по концептам и `iterate`

`plan` — продвинутое планирование (несколько концептов, эксперименты с метками). В чате по умолчанию — `pack`.

```sh
python factory.py plan --concept C01 --vary hook --n 2 --ratios 1:1 --model alt
python factory.py plan --concept C01 --vary formula --n 5 --ratios 1:1 --model alt
python factory.py plan --concepts C01,C02,C10 --n 1 --ratios 1:1 --model alt
python factory.py plan --from-file plans/formulas-C01-C10-2026-10-03.json --model alt
python factory.py iterate --from AIF_031_v1_1x1 --change emotion=calm scene=S02
python factory.py iterate --from AIF_031_v1_1x1 --vary scene --n 3
```

### `plan --concept / --concepts / --from-file`

- Источник ровно один: `--concept`, `--concepts a,b` (без повторов) или `--from-file`. Несовместимо с `--spread`, `--hook`, `--hook-id`,
  `--angle`, `--format`, `--persona`, `--style`, `--awareness` (код 3: `use --change axis=value`); `--variants` только 1.
- **Без `--vary` идёт перебор хуков концепта** (`hook_ids`), `--n` по умолчанию **12** — получится столько картинок, сколько хуков подходит
  (`note: axis hook has only 3 compatible distinct prompts; stopped before 12, no repeats.`). Нужна одна база — `--n 1`.
- `--n` — сколько картинок на концепт (база + вариации оси `--vary`). Значения оси, которые несовместимы, пропускаются с `skip …` в stderr.
- `--ratios` задаёт только **соотношение базы** (первое подходящее) и кандидатов оси `ratio`; перечисление нескольких соотношений
  не размножает картинки — для этого `--vary ratio --ratios 1:1,9:16,4:5`.
- В `plan` формула реализуется только при `--vary formula` или `--change formula=…` (иначе `formula_status: intended`, копия из направления).
  Поэтому базы `plan` и `pack` одного концепта обычно различаются и друг друга не переиспользуют.
- Модель: `--model` или стиль; `explainer`/`story` — всегда `alt`.
- Все строки проверяются **до** записи; промпт, уже спланированный с тем же префиксом, — `duplicate refused` (код 3). Линтер — код 2;
  `--allow-risky` превращает блоки в флаги (только по решению Max). Кап — 60 кредитов, `--max-credits` — только Max.

`--from-file` — JSON-список строк `{concept, vary, n, change, ratios, label, base}` (другие ключи — ошибка):
`change` — объект `{"axis": "value"}` или список `"axis=value"`; `ratios` — список или строка через запятую; `n` — целое ≥1 (по умолчанию 1);
`label` — уникальная метка; `base` — метка **более ранней** строки. CLI `--vary/--change` с `--from-file` запрещены.
Строки с `label` получают `experiment: <label>`; строка с `base` сравнивается с **первой картинкой** базовой строки: `base_ref`, `changed`
и `locked` считаются по эффективным снимкам (не по запросу), `kind: variation`. Пример однофакторного A/B:

```json
[
 {"concept": "C02", "label": "A", "n": 1, "ratios": ["1:1"], "change": {"brand": "on"}},
 {"concept": "C02", "label": "B", "base": "A", "n": 1, "ratios": ["1:1"], "change": {"brand": "on", "scene": "S18"}},
 {"concept": "C02", "label": "C", "base": "A", "n": 2, "vary": "style", "ratios": ["1:1"], "change": {"brand": "on"}}
]
```

`show` покажет `exp B vs AIF_007_v1_1x1`, в `items.csv` появятся колонки `experiment`, `base_ref`.

### `iterate --from <id>` — «то же, но …» от одной картинки

- Родитель ищется во всех batch папки `--out`; префикс и уровень осознанности берутся у родителя.
- Нужно `--change` и/или `--vary` (иначе `nothing to change`, код 3). Без `--vary` — одна картинка; с `--vary` — до `--n` (по умолчанию 4).
- Картинка получает номер концепта родителя и следующий свободный `v` (`AIF_001_v3_1x1`), `kind: iteration`, `parent_id`, `changed` относительно
  снимка родителя (`from AIF_001_v1_1x1 (scene: S11→S03)` в `show`).
- У `iterate` есть `--model`; без него используется static_default=chatgpt, включая grid.
- Если родитель реализовал формулу, итерация тоже собирает её. Для старых картинок без снимка концепта снимок восстанавливается из секций промпта,
  а `changed` дополнительно раскрывает `staging`/`composition`/`copy`.

Код: `factory.py:cmd_plan, concept_requests, attribute_experiments, find_parent, reserve_iterations`, `concepts.py:concept_slots, iteration_slots,
parent_snapshot, plan_snapshot_items`.

---

## 5. Формулы `PAS` / `BAB` / `FAB` / `HSO` / `contrast` (`--vary formula`)

Формула меняет **только текст на картинке** (TEXT OVERLAY); сцена, герой, композиция и модель — те же. Текст собирается тем же компилятором,
что видео (`vif_script.py`), и проецируется на слоты статики.

| Формула | Обязательные роли по порядку |
|---|---|
| `PAS` | hook → problem → pain → mechanism → offer → cta |
| `BAB` | hook → before → after → mechanism → offer → cta |
| `FAB` | hook → feature → advantage → benefit → offer → cta |
| `HSO` | hook → story → offer → cta (метка «Dramatization») |
| `contrast` | hook → problem → mechanism → offer → cta |

- **Хук — дословно из банка.** Остальные роли — строки `angles.json → static_formula_roles` с переопределением `concepts.json → static_formula_roles`;
  для `story_note` и `text_density=story` поверх — `*_story_roles` (от первого лица). CTA — роль `cta` направления («Check your email free.»),
  а не CTA уровня осознанности.
- Каждая роль проверяется на смысл (problem — про блокировку/звонки/номер, mechanism — про сайты/листинги, offer — про запросы, story — «I/my» …).
- Раскладка по формату и `text_density`:

| Случай | Куда идут роли |
|---|---|
| обычный (`character_text`, `alert_card`, `meme_text`, `hook_sub_cta`…) | все роли тела — одной строкой подзаголовка |
| `explainer` | первая роль — подзаголовок, далее 2 строки объяснения + 2 буллета (добираются `proof`, `advantage`, `benefit`); меньше 4 строк — отказ |
| `story_note` или `story` | роли тела — абзац истории + «Dramatization» |
| `before_after` | только `BAB`/`contrast`, плотность нет или `hook_sub_cta`: первые две роли — подписи панелей, остальное — подзаголовок |
| `chat_screenshot` | всегда отказ |
| `hook` / `hook_sub` | отказ: роли не помещаются |

- `formula_status: implemented` у item — только если все роли есть в TEXT OVERLAY по порядку; `intended` — формула лишь задекларирована,
  копия обычная.
- Отказы (честные, концепт не меняется): `C01/PAS: PAS: density=hook missing required roles: problem, pain, mechanism, offer, cta`;
  `C10/PAS: PAS: before_after capacity lacks ordered roles: …`; `missing required roles: before` (роль не написана);
  `format capacity 71/60 words; required roles may not be dropped`; цифры хука вне proof points (`number:3`) — у формулы белый список только proof points.
- **В `pack` база по умолчанию уже собрана по формуле концепта**, если это проходит аудит. Поэтому `--vary formula` даёт вариации только текста,
  а хуки с цифрами (H004 «3 years blocking spam calls like an idiot») в `pack` недоступны.
- Длинный текст формул — только на `--model alt` (Nano Banana Pro задваивает слова).
- В `plan --vary formula` несовместимые формулы пропускаются (`skip formula=…`); если не собирается и формула концепта, базой становится
  первый успешно собранный вариант.

Код: `vif_script.py:FORMULAS, check_roles, compile_formula, project_static`, `concepts.py:resolve_snapshot` (ветка `_static_formula`),
`concepts.py:semantic_flags` (правила `formula_*`), `pack.py:base_slot`.

---

## 6. Очередь хуков

### Где хуки используются

| Путь | Откуда берётся хук |
|---|---|
| `plan --spread` и явный `plan --angle --format` без `--hook` | очередь `rank_hooks` + разведка каждого 3-го слота (`pick_hook`) |
| `plan --concept` | `hook_ids` концепта в их порядке |
| `pack` вариации хука | совместимые однофакторные кандидаты по очереди `rank_hooks`, как `top` меню |
| `pack options` | весь usable-банк, отсортированный очередью |

### `hooks rank` (бесплатно, ничего не пишет)

```sh
python factory.py hooks rank --angle spam_calls --format character_text
python factory.py hooks rank --awareness SA --json
python factory.py hooks rank --include-losers
```

Фильтры: `--angle`, `--awareness UA|PA|SA|PrA` (хуки без тега считаются `PA`), `--format` (тип хука ∈ `formats.json → hook_types` и `allowed_formats`),
без `--include-losers` — только `use: true`. Колонки: `id signal buys spend cpa to s angle type text`, `*` в `s` — сейчас сезон, `[recipe]` — есть рецепт.
JSON: `id, signal, stats, season, angle, type, awareness, personas, allowed_formats, text`.
Неизвестный `--format` падает трассировкой (код 1) — передавайте только ключи `formats.json`.

Порядок (`rank_hooks`): уровень → покупки по убыванию → CPA по возрастанию → порядок банка. Уровни (`TIERS`):
`winner` 0 · `proven` 1 · `promising` 2 · сезонный 3 · `test`/`plan`/`draft`/`signal` 4 · `dossier` (и нет сигнала, и `policy`) 5 · `low_data` 6 · `loser` 7.
Хук уровня ≥4 в своём сезоне поднимается на уровень 3.

### Сигнал, критерий, `hooks refresh`

`presets/criteria.json` (решение Max 30.09.2026) — один критерий для всех тестов:

| Сигнал | Условие по `stats` |
|---|---|
| `winner` | покупок ≥ 5 и CPA ≤ $80 (Max 06.10; было $87) |
| `proven` | покупок ≥ 5 и CPA ≤ $130 |
| `promising` | покупок ≥ 2 и CPA ≤ $130 |
| `loser` | $150 расхода без покупки, или ≥ 2 покупок и CPA > $150 |
| `low_data` | всё остальное |

`python factory.py hooks refresh` пересчитывает `signal` у хуков со `stats` и `use` (`winner/proven/promising` → `true`, `loser` → `false`,
`low_data` сохраняет прежний `use`) и **перезаписывает `presets/hooks.json`** (меняет отпечаток пресетов). Это правка пресетов — только в задаче
разработки или по просьбе Max, потом `concepts check` и тесты. `stats` (spend, purchases, cpa, period…) вносятся в `hooks.json` вручную —
команды импорта цифр нет. Хуки без `stats` (досье, черновики) refresh не трогает.

### Рецепты доказанных исполнений

У 5 хуков (`H002`, `H003`, `H004`, `H005`, `H037`) есть `recipe`: `scene`, `visual`, `sub`, `mechanism`, `keep`, `avoid`, `source_files`.
В старом пути (`plan --spread`/явный plan): `scene` заменяет момент персоны в ENVIRONMENT, `visual` дописывается в COMPOSITION, `sub` —
подзаголовок. В пути концептов `sub` тоже используется (если формула не реализована), а сцена — нейтральная адаптация рецепта в `scenes.json`
(`source_recipe`: S11 ← H002, S12 ← H004, S13 ← H003, S14 ← H037). `mechanism/keep/avoid/source_files` — для людей.
`allowed_formats` прибивает хук к форматам, где он доказан (H037 — только `alert_card`/`meme_text`).

### Разведка нового хука

`explore_sequence`: доказанные (уровни 0–2) идут первыми, но каждый `explore_every`-й слот (сейчас 3, минимум 2) отдаётся следующему
непроверенному (сезонные — тоже «непроверенные»). Без доказанных — просто очередь. Счётчик — на пару «направление × формат» в `--spread`;
в явном `plan` (k = 0) берётся первый хук очереди, в концептах и пачках разведки нет.

### Сезонные хуки

`season: {"from": "MM-DD", "to": "MM-DD", "why": "…"}`, окно может переходить через год. Сейчас 5 Medicare-хуков (`H069`, `H089`, `H113`, `H138`, `H145`)
с окном 10-01…12-07 (Medicare Open Enrollment). В сезоне непроверенный хук поднимается выше `test/dossier`, вне сезона возвращается.
Дату для проверки фиксирует `FACTORY_NOW=2026-11-01T12:00:00+03:00`.

### Осознанность `UA` / `PA` / `SA` / `PrA`

| Уровень | Подзаголовок (из `angles.json`) | CTA |
|---|---|---|
| `UA` Unaware | `reveal` (разоблачение проблемы) | Take the free check |
| `PA` Problem aware | `short_promise` / `promise` | Take the free check |
| `SA` Solution aware | `sa_sub` (отличие: источник + перепроверка) | See your real result first |
| `PrA` Product aware | `pra_sub` (доказательство + возврат денег) | Try it, 30-day money-back |

Хук несёт список уровней (`awareness`, по умолчанию `PA`); концепт — один уровень, и все его хуки обязаны его иметь. В старом пути
`plan --awareness SA` берёт только хуки уровня и меняет копию; явный хук другого уровня — код 3, а не подмена.
Подзаголовок, повторяющий хук, теряет только повторяющее предложение. При реализованной формуле CTA — роль `cta` формулы.

Код: `factory.py:TIERS, in_season, hook_tier, rank_hooks, explore_sequence, pick_hook, cmd_hooks, signal_from_stats, hook_awareness`,
`prompt_builder.py:AWARENESS, make_copy`.

---

## 7. Семантический аудит (`concepts audit`)

Независимый «оракул»: читает **отрисованный текст промпта** (а не идентификаторы) и ищет противоречия, которые модель нарисует как брак.
Запускается в `concepts check`/`audit`, а его функция `conflict_flags` — на каждом item в `pack` (блок, код 2) и снова перед `gen`.

Что перебирает: все сцены библиотеки × все стили × ветки с человеком/без; каждый концепт × формат: базу, взаимодействия
`text_side` × `framing` × сцена (с `brand=on`), перебор каждой оси, все пары вариаций на атрибуцию, явные переходы на любое значение
и напечатанные «ремонты»; плюс покрытие формул (каждый концепт × формат × плотность × формула, включая отказы).
`--json` отдаёт `items, pairs, conflicts, rules, by_concept, by_axis, records, notes, coverage, interaction_coverage, formula_coverage`.
Норма — **0 конфликтов**; любой конфликт = код 2 и задача разработки.

| Группа | Правила | Что ловит |
|---|---|---|
| Формулы | `formula_roles_in_overlay`, `formula_format_capacity`, `formula_attribution` | роли не по порядку в тексте; не влезло/плотность hook; смена формулы тронула не только TEXT OVERLAY или модель |
| Текст на картинке | `instruction_without_string`, `free_outside_cta`, `text_density_vs_slots`, `text_density_vs_model`, `overlay_word_budget` | инструкция к кнопке/подзаголовку без самой строки; «free» вне CTA; слоты не соответствуют плотности; explainer/story не на GPT Image; лимит слов |
| Композиция | `text_side_vs_composition`, `framing_vs_format`, `framing_vs_scene`, `studio_vs_location`, `prose_hygiene`, `thin_staging` | текст не с той стороны/герой вылезает; кадр против формата/сцены; студийный фон в кухне; грязная проза, два «safe margins»; бедная сцена (мало слов, реквизита, света, фактур) |
| Бренд | `brand_typography`, `two_font_sources` | бренд включён, а в TYPOGRAPHY нет Geist/палитры/кнопки; два источника шрифта |
| Архетипы | `archetype_vs_emotion`, `archetype_vs_cast`, `stylized_vs_medium`, `expert_authority_costume`, `stylized_likeness`, `synthetic_face`, `persona_hair_override`, `object_hero` | «эксперт» с тревожным лицом; архетип без человека; мультяшный герой в фото; форма/значок/«FTC»; узнаваемые персонажи; нет «Synthetic adult face…»; архетип меняет волосы/возраст; предмет-герой описан неоднозначно |
| Время и эмоция | `temporal_text_vs_state`, `emotion_text_vs_role`, `relaxed_scene_vs_before_emotion`, `after_emotion_vs_present_pain`, `persona_fixed_emotion`, `recipe_fixed_emotion`, `selfie_fixed_emotion` | «до»-сцена с «после»-лицом, расхождение `time_state`/`arc_role` с текстом, зашитые в описание выражения |
| Кастинг и пол | `hook_subject_vs_cast`, `cast_vs_persona`, `recipe_gender_vs_persona` | «He thought…» с героиней; роли сцены против пола персоны |
| Сюжет хука | `hook_subject_vs_panels`, `scene_subject_vs_fixed_listing_panels`, `doctor_hook_vs_weeks_later_scene` | тема хука (повтор, бумаги, источник) против сцены/панелей; «врач» в «после»-сцене |
| Экран | `screen_Unknown_vs_unreadable`, `screen_allowlist_vs_surface`, `screen_visible_vs_pose`, `scene_phone_face_down_vs_recipe_pose`, `scene_no_status_words_vs_Removal_requested_stamp` | экран «Unknown» и одновременно «никакого текста»; устройство в copy-only формате; экран виден при телефоне у уха/экраном вниз; штамп против запрета статусов |
| Прочее | `scene_vs_persona_setting`, `grammar_context`, `person_text_in_object_prompt`, `photo_terms_in_nonphoto_style` | крыльцо и кухня разом; «?.»; люди в промпте без людей; объективы/боке в иллюстрации |
| Целостность | `effective_snapshot_truth`, `attribution_truth`, `duplicate_prompt`, `lint_guardrail`, `library_validation` | промпт не пересобирается из снимка (в т. ч. после правки пресетов); `changed/locked` врут; дубль; блок линтера/гардрейла или сломанный ремонт; ошибки `validate_concepts` |

Код: `concepts.py:RULES, semantic_flags, controlled_semantic_flags, conflict_flags, attribution_flags, audit_concepts, print_audit, print_transitions,
transition_changes`, `factory.py:cmd_concepts`, `static_exec.py:submit_batch` (повтор аудита перед `gen`).

---

## Расхождения со старыми доками (на 04.10.2026)

| Файл | Что написано | Что в коде |
|---|---|---|
| ✅ `capabilities --json → defaults` (до 04.10) | `"model": "alt (gpt_image_2_5)"`, `"brand": "on"` | (текст `capabilities` уточнён 04.10) это рекомендации чата: у `pack` без `--model` модель chatgpt (подписка), `brand` по умолчанию `off` (`pack.py:cmd_pack`, `concepts.py:axis_defaults`, `factory.py:_model_for`) |
| README.md, «Пакеты для Telegram» | «хуки сортируются очередью planner (winner/proven первыми)» | после BRIEF-29 одинаково в меню и `pack --vary hook`/`--mix hook` (`pack.py:menu, rank_options`) |
| HERMES.md, Defaults | «a 4-pack ≈ 6, a pack on an existing base ≈ 4.5» | верно только с `--model alt`; без него подписка, 0 кредитов и подтверждение N картинок (`factory.py:_model_for`) |
| HERMES.md шаг 3, README | «если база уже есть … она переиспользуется» | ищется по любому **спланированному** batch, даже не сгенерированному; несгенерированная база не предупреждается и в `album` будет `blocked` (`pack.py:cmd_pack, base_issues`) |
| README.md, «Пакеты» | «Для формулы используется совместимая реализованная база» | `pack` собирает базу по формуле концепта **всегда**, когда это проходит аудит, а не только при `--vary formula` (`pack.py:base_slot`) |
| README.md, «Оси урока 1 и бренд» | бренд «включается для новых осей» | только в `plan`/`iterate`; в `pack` нужен явный `--change brand=on` (`concepts.py:_slots`, `pack.py:alternatives`) |
| README.md, HERMES.md | `pack options` — «что можно менять» | меню всегда от базы концепта по умолчанию: `--change`/`--ratios` игнорируются, в `change` стоит `brand=off` (`pack.py:cmd_pack` ветка `options`, `menu_alternatives`) |
| README.md, «Управляемые концепты» | «approved / draft» как свойство концепта | статус на планирование не влияет; `approved` допустим только при `dossier_angle: A1` (`concepts.py:validate_concepts`) |
| README.md | `concepts audit` — «2 502 промпта» | сейчас `2804 items, 2079 pairs` (растёт с библиотекой) |
| README.md, «Пресеты → hooks.json» | `winner`/`signal` ≥ 3 покупок и CPA ≤ $130; `loser` ≥ 3 покупок и CPA > $130 | `criteria.json`: winner ≥5 и ≤$87, proven ≥5 и ≤$130, promising ≥2 и ≤$130, loser — $150 без покупки или ≥2 покупок и CPA > $150 (`factory.py:signal_from_stats`) |
| `hooks rank` (подвал вывода) | «every 3rd slot explores an untested hook» | разведка только в `plan --spread` (и в явном plan k=0 — без неё); концепты и пачки её не используют (`factory.py:pick_hook`) |

## Grid-концепты и ось `model`

C17→G01, C18→G02 approved; C19→G03, C20→G04, C21→G05, C22→G06 draft. Разрешённое исключение из старой схемы approved=A1 — авторские approved grid-рецепты: статус концепта совпадает с рецептом. Коллизии IDs с параллельным staging надо перепроверить при установке.

Для info_grid доступны ratio (9:16/4:5) и model (grid/alt/default/chatgpt). `--vary model` не совмещается с `--model`, начальный профиль можно задать `--change model=alt`. Остальные оси честно недоступны: копия/визуалы закреплены `grids.json`. Ось model у старых концептов недоступна, для них используйте прежний флаг `--model`. Пачка grid допускает `--size 1`; старые размеры 2..6 сохранены. Меню показывает отказ и draft-статус карточки; пример `python factory.py pack options C17 --json`.

Рецепт и чистые поля copy.tiles записываются в snapshot; промпт проверяется отдельным grid oracle, включая точность строк и полную пересборку. Атрибуция ratio меняет только компоновку, model — только исполнителя и цену; JSON-копия неизменна. Разные модели могут использовать один и тот же exact prompt.

## Round 3: модель нового пакета

Без --model новая статика, включая info_grid и pack like, использует static_default=chatgpt. Старые batch items не меняются. Переиспользование базы требует совпадения prompt и модели, поэтому старый Higgsfield base не создаёт смешанный subscription batch. Summary и кнопка: «N картинок по подписке · 0 кр.»; после кнопки Max — gen --confirm-images N. Явный --model default/alt/grid выбирает Higgsfield. Для сравнения grid-моделей --vary model остаётся доступен, но mixed batch не генерируется: отправляйте отдельные однородные батчи.

## Параметры производства BRIEF-36

`pack`, `pack like`, `plan`, `redo`, `iterate` принимают повторяемый `--ref R001[:role]`
(до 3 картинок), `--grid-style-ref G01`, `--prompt-rev 1|2`, `--disclosure omit|allow`.
Новые планы: ревизия 2, disclosure=omit. Старый item без prompt_rev передаёт ревизию 1
в redo/pack like; переход явный. Вариации наследуют refs базы. Эти параметры не являются
осями однофакторного эксперимента. `pack options` и `capabilities --json` показывают реестр
refs, роли и лимит; [процедура регистрации](statics.md).
# Дополнение 39: наборы урока 3

Fix-2: проверка разнообразия сравнивает текст недоминантных плиток независимо от регистра, пунктуации и порядка.
Совпадение не менее 75% плиток меньшего из двух концептов даёт отказ; разные framework/segmentation/style его не отменяют.
Общий CTA финальной плитки допустим. Это проверка содержательных повторов, не понимание любых перефразировок.

```powershell
python factory.py grids draft --angle spam_calls --n 6
python factory.py grids check-set
python factory.py grids check-set --file out/grids.json
python factory.py grids approve GD_ID --evidence "Max: утверждаю этот грид"
python factory.py plan --explore --n 24 --with-grids
```

Draft использует read-only Codex, полный мета-промпт урока и досье. Шесть фреймворков проходят validate_grids, линтер и гардрейлы; новые строки остаются use:false до слов Max. Проверяются cinematic/minimalist/pastel/photo-like/emotional, минимум два анти-совета по содержанию, разная сегментация, доминирующий финал и новые заголовки 1–3 слова. Check-set старой библиотеки может показать старые четырёхсловные заголовки: она не переписывается. Approve повторяет проверки сета, фиксирует его SHA. Разведка берёт только approved, максимум 20% батча. `wardrobe` — поле профиля, не новая независимая pack-ось; старые одноосевые эксперименты сохранены.
