# Студия — единый маршрут заказа из чата

## Новая статика и анимация: разные исполнения (41)

Новый заказ `studio new --media static` или `--media animated` по умолчанию получает версию исполнения 41.
Студия спрашивает формат, включая «Разные — показ», раскладку, стиль и шрифт. «Подобрать разные исполнения» оставляет ось открытой;
конкретный выбор фиксирует её. Если выбран один формат, предлагается тест одной оси; показ выбирается явно.
Карточка описывает композицию по-русски, показывает точный текст и все исполнения пака. Старые сохранённые заказы работают по прежнему контракту.
`studio new --mode test` создаёт заказ прежнего однофакторного маршрута; `--mode explore` сохраняет отдельную разведку.

```powershell
python factory.py studio new --media static --basis concept:C27 --quick
python factory.py studio new --media animated --basis concept:C27 --set format=F14 --set typography=mono --quick
```

Quick остаётся предложением завода, не согласием Max. После карточки — отдельные согласия на образец и пак.
Состав исполнений фиксируется при подготовке карточки, поэтому обновление реестра экспериментов не заменяет одобренные варианты.
Перед планированием нового заказа студия синхронизирует эксперименты; сохранённые планы учитываются для новизны следующего заказа
со статусом `planned`, отдельно от готовых изображений с `qa_pass`. Новизна сверяется по исполнению, в том числе у одобренных FD-копий.
Семейства с обязательными строками body не предлагаются при `missing_slots`; студия показывает совместимые форматы без сочинения текста.
Для локальной карточки выбирается исполнимый CSS-стиль, фотографические стили предлагаются только при наличии платы.
Для модели студия показывает подготовку сцен без текста и последующий локальный оверлей; локальные карточки идут сразу в рендер.
Анимация берёт готовый PNG из `stills/` только с актуальным DOM/OCR/plate QA и SHA, затем обычные attach → оценка → зум.
До зума отдельно проверяются весь текст и его сохранность при обрезке.

## Режим explore

`python factory.py studio new --media static --mode explore --set n=40 [--set angle=spam_calls]` показывает все элементы: профиль,
герой, сцена, стиль/действующий рендер, пропорции, **точный текст каждого**, отпечаток входов. По умолчанию brand=off, явно в карточке;
brand=on отключает типографику профиля и отмечает её неактивной. Дополнительные пункты: profiles, seed, no_refs=true/false.
Только static, ChatGPT, rev3. Обычный маршрут прежний; заказы/родители сохраняют ревизию, исторический без поля — rev1.
План замораживается в order.json при первой карточке; ID резервируются общим allocator, дата/пресеты/реестры его не пересчитывают.
Sample — первые четыре элемента разных профилей; pack — ровно оставшиеся элементы той же карточки, без новых.

| Этап | Команда | Привязка |
|---|---|---|
| Карточка | `studio approve --order <id> --card --evidence "утверждаю"` | версия, SHA замороженного плана и активные элементы |
| Образец | `studio go --order <id> --sample` → `gen --batch <dir> --confirm-images 4` | утверждённая карточка; кнопка «Сгенерить 4 картинки по подписке · 0 кр.» |
| Оценка | `studio review --order <id> --v approve --evidence "образцы ок"` | версия, ID и SHA-256 всех четырёх PNG |
| Согласие на пак | `studio approve --order <id> --pack --credits 0 --images 36 --evidence "пак 36"` | оценка нынешних файлов, SHA остатка и точное M |
| Пак | `studio go --order <id> --pack` → `gen --confirm-images 36` | ровно остаток карточки; при возобновлении точное оставшееся число |

Только после завершения четырёх образцов и до запуска пака `python factory.py studio set --order <id> --set drop_profiles=night_flash,home_ugc`
удаляет элементы остатка замороженного плана. Первые четыре разных профиля полного плана остаются образцами и видны в карточке.
Нужны повторное утверждение карточки **и оценка неизменного набора четырёх образцов** для новой версии;
повторная генерация образцов не требуется. Подмена любого PNG аннулирует оценку и согласие пака. Вернуть исключённые элементы нельзя.
При M=0 (N=4 или удалены все оставшиеся профили) заказ завершается после оценки образцов; согласие/запуск пака и пустой batch не создаются.
M берётся из card.pack.images, число для возобновления gen — из status.todo. Перед каждой кнопкой и каждой отправкой gen
проверяются текущие согласия, версия заказа и отпечаток плана. Файл образца сверяется с путём результата текущего job и SHA при ingest.

Код: `studio.py` (команда `factory.py studio …`). ТЗ и критика: `BRIEF-35.md`, `REVIEW-35-design.md` (корень `_staging35/` на 05.10.2026).

**Зачем.** До 05.10.2026 заказ креатива в чате каждый раз шёл по-разному: Hermes сам придумывал вопросы и варианты (визуальные направления,
сцены), ни один вариант не опирался на результаты рекламы, ответы копились в самописном JSON, а согласованное могло потеряться по дороге к
исполнителю. Студия делает маршрут одинаковым: **варианты считает код** (данные рекламы `learn`, досье `dossier`, банк хуков, и только то, что
исполнитель реально отрисует — `pack.menu`), карточка заказа **сверяется с реальным планом исполнителя** до денег, а согласия Max привязаны к
версии карточки, к файлу образца и к сумме пака.

Студия **ничего не тратит и не рендерит сама**: образец и пак статики — обычные батчи `pack` (по умолчанию ChatGPT по подписке Max —
`gen --confirm-images N` после кнопки, 0 кр.; Higgsfield — `gen --confirm-credits N`), зум Tixu — локальный `creative_control/tixu_zoom.py`
(0 кредитов), видео — план `vif.py` (деньги — его леджер). Все денежные ворота исполнителей остаются как были.

## 1. Маршрут

```
studio new --media static|animated|video     → раунд 1 вопросов (основа …)
studio set --order <id> --set k=v [--set …]   → следующий раунд …  (повторять, пока не «все пункты согласованы»)
studio card --order <id>                      → карточка: все параметры, точный текст, цены из плана исполнителя, проверка
studio approve --order <id> --card --evidence "<слова Max>"
studio go --order <id> --sample               → батч образца (статика и зум) / план vif (видео); один раз на заказ
   статика: кнопка «Сгенерить (1 картинка по подписке · 0 кр.)» → gen --batch … --confirm-images 1 → album
            (Higgsfield: «Сгенерить (N кр.)» → gen --batch … --confirm-credits N)
   зум:     та же кнопка → gen → studio attach --order <id> → studio review --stage image … → studio go --render
   видео:   по video.md (леджер, «go» на сумму, submit) → studio attach --order <id> --file <итоговый mp4 своего запроса>
studio review --order <id> --v approve|rework|reject --evidence "<слова Max>"    (привязка к SHA-256 файла образца)
studio card --order <id>                      → пак: вариации и цена
studio approve --order <id> --pack --credits N --evidence "<слова Max>"
studio go --order <id> --pack                 → батч пака (база = одобренный образец, тот же PNG) → кнопка → gen
```

Примеры (из папки `factory/`):

```
python factory.py studio menu
python factory.py studio new --media static
python factory.py studio new --media animated --basis own:PP_036 --set ratio=9:16
python factory.py studio new --media video --quick
python factory.py studio next --order STU-20261005-001
python factory.py studio options --order STU-20261005-001 --key hook
python factory.py studio set --order STU-20261005-001 --set hook=H002 --set persona=woman_55
python factory.py studio card --order STU-20261005-001
python factory.py studio approve --order STU-20261005-001 --card --evidence "Max: утверждаю"
python factory.py studio go --order STU-20261005-001 --sample
python factory.py studio attach --order STU-20261005-002
python factory.py studio attach --order STU-20261005-002 --file C:/Users/Max/Downloads/chatgpt.png
python factory.py studio review --order STU-20261005-002 --stage image --v approve --evidence "Max: картинка ок"
python factory.py studio go --order STU-20261005-002 --render
python factory.py studio review --order STU-20261005-001 --v approve --evidence "Max: образец ок"
python factory.py studio approve --order STU-20261005-001 --pack --credits 5 --evidence "Max: пак на 5"
python factory.py studio go --order STU-20261005-001 --pack
python factory.py studio list
python factory.py studio card --order STU-20261008-001 --telegram   # понятная карточка для Max в Telegram (дословно)
```

`--json` у любой команды (включая `menu`) — структурный ответ для Hermes. Ответы заказа: `out-studio/<id>/order.json` (не править руками).

### Согласие на показанную версию (Fix-1, 08.10.2026)

Пульт и Hermes могут привязать ответ Max к сохранённому снимку просмотра. Значения берутся **до показа**,
не обновляются перед записью согласия. Проверка и сохранение выполняются под одной блокировкой заказа;
устаревшая карточка или образец требуют нового просмотра и нового ответа Max.

```sh
python factory.py studio card --order <id> --telegram --json
python factory.py studio approve --order <id> --card --expect-version <version> --expect-card-sha256 <card_sha256> --evidence "<слова Max>" --json
python factory.py studio approve --order <id> --pack --credits <N> --expect-version <version> --expect-card-sha256 <card_sha256> --evidence "<слова Max>" --json
python factory.py studio preview --order <id> --json
python factory.py studio preview --order <id> --stage image --json
python factory.py studio review --order <id> --v approve --expect-version <version> --expect-file <показанный файл> --expect-sha <sha256> --evidence "<слова Max>" --json
```

`card --telegram --json` возвращает карточку с дополнительным полем `text`: человеческий текст и
`version/card_sha256` построены из одного снимка. Без `--json` Telegram-текст остаётся обычным текстом.
`approve --pack` проверяет тот же `card_sha256`, включая план пака и идентичность одобренного образца:
`progress.reviewed_files` содержит файл и SHA-256, а в explore `sample.reviewed_files` — все четыре файла,
их SHA-256 и ID. Замена даже одного файла с повторным одобрением меняет хеш карточки, в том числе при
прежней версии заказа, плане и цене. Проверка проходит под блокировкой записи: старая вкладка получает
«Карточка изменилась; обновите карточку и подтвердите заново». Explore по-прежнему требует `--images M`.

`preview --json` возвращает `{order, version, stage, files, sha256}`. `files` — список `{file, sha256}`;
для explore также `id`, список из четырёх файлов, а верхний `sha256` — совокупный отпечаток студии.
По умолчанию `stage=video` означает готовый образец (включая статический PNG); `image` — картинку перед зумом.
В `review` передают `--expect-file` для каждого показанного файла в порядке `preview.files`, один верхний
`--expect-sha` и `--expect-version`; этап должен совпадать с просмотром. Все три вердикта проверяются одинаково.
Несовпадение = отказ «образец изменился, обновите» без записи вердикта. `image_review --json` теперь содержит
`file` вместе с прежним `sha256`; согласие на пак содержит `card_sha256` вместе с `plan_sha256`.

Новые флаги необязательны для CLI: без них прежние вызовы сохраняют поведение. Для защиты от устаревшего
просмотра передавайте весь набор; пульт требует его всегда. `preview` ничего не утверждает и не запускает.

## 2. Вопросы по медиа

Вопросы идут группами (одна группа = один `clarify` в чате, ≤ 5 вопросов, ≤ 4 варианта, первый — ⭐ рекомендация с «почему»). Вопрос
появляется, когда ответы, от которых он зависит, уже есть (формат — после основы, герой/сцена — после формата и пропорций).

| Медиа | Группы |
|---|---|
| `static` | Основа (+ где рисуем картинку) · Формат (формат, пропорции) · Текст и визуал (хук, герой, сцена, эмоция, бренд) · Пак (что меняем, размер) — 4–5 раундов («где рисуем» спрашивается после выбора концепта), с `--basis` на раунд меньше |
| `animated` | Основа (+ откуда картинка) · Формат · Текст и визуал · Движение, звук и пак (зум, длительность, музыка, ось, размер) — 4–5 раундов |
| `video` | Основа · Тип видео (рецепт, пропорции → длительность) · Текст и герой (хук, герой, сцена, бренд) — пака нет (см. §6) |

Откуда варианты:
- **основа** — `own:PP_xx`: свои концепты с оценкой CP 4 → 3 → 2 из `learn` (решение Max 05.10, 70 %), с версией файла, которая реально
  продавала, и концептом завода с тем же текстом хука (по тегам админки); `concept:Cxx` — концепты завода. Если у основы несколько
  концептов завода — отдельный вопрос «Концепт» (только из них), один — подставляется сам. Механики виннеров конкурентов (30 %) и сезонный
  угол без концепта (A3 Medicare) — **заметки**, не варианты: на них нужен новый концепт (бриф CP / задача разработки); ближайший концепт по
  направлению адаптацией референса не считается. Исходник продавал как видео, а делаем статику — карточка пишет «новая гипотеза, CPA не
  наследуется».
- **формат, пропорции, хук, герой, сцена, эмоция** — только значения, которые `pack.menu` считает исполнимыми для этого концепта (с
  сопутствующими сменами). Хуки: три по данным рекламы/банку + один «разведка» (новый текст из досье, тип хука не из тех, что в рекламе
  дорогие). Текст — только из банка; свой текст не принимается.
- **где рисуем картинку** (`image_source`) — ChatGPT по подписке Max ⭐ (0 кр., квота подписки; по умолчанию для всей статики, решение Max
  05.10), Higgsfield GPT Image 2.5 (≈1,5 кр., меньше дефектов текста на исторической проверке 0/11), для инфографики — Higgsfield GPT Image 2
  (2k, ≈6,5 кр., так рисовали одобренные G01/G02). У инфографики (C17–C22) оси героя/сцены/эмоции/хука/бренда не задаются — фиксированы
  концептом (палитра своя); **пака у инфографики нет** — только образец, другой формат (9:16 / 4:5) или модель — отдельным заказом. Весь
  текст плиток (заголовки и строки) печатается в карточке и проверяется OCR.
- **бренд** — фирменный стиль PersProtect (шрифт Geist и цвета сайта; логотип-картинку модель не рисует) или без него; уходит в план
  исполнителя и сверяется в карточке.
- **пак** — оси, у которых хватает вариаций на размер пака (одна ось на пак — правило книги CP); размер 4 (образец + 3), 3, 6 или 1.
- **зум** — breathe (как у Tixu: +5 % и обратно) или push; 15/20 с; музыка: «без музыки» (можно в рекламу), одобренные треки, прототип
  (только превью).
- **видео** — рецепты `production_tested`; длительности проверяются реальным планом vif (копия C01 не влезает в 20 с — 20 не предлагается);
  размер пака — сколько вариаций реально даёт ось.

`studio new --quick` заполняет всё рекомендациями и сразу показывает карточку — это **предложение**: пункты помечены «не подтверждены Max»,
пока он не утвердит карточку целиком. Если `new` отказал (например, `--quick` с неисполнимой просьбой), заказ всё равно сохранён со сказанным
и причиной — продолжение: `studio next --order <id>`. `studio new --like <id>` начинает новый заказ с ответов прежнего (как предложений; тот
же вид медиа, если `--media` не указан); разрешение на приписку **не наследуется** — его даёт Max для каждого заказа.

Сказанное Max заранее (`--set ratio=1:1 --set brand=off` ещё до основы) запоминается и применяется, когда вопрос становится проверяемым; если
так нельзя — вопрос задаётся с пометкой «просили …, так нельзя», а в карточке пункт стоит с «✗». То же — для пункта, который задаёт сам
концепт (у инфографики бренд, хук, формат): просьба не пропадает молча, а становится «✗» с причиной. Снять пункт или просьбу —
`studio set --order <id> --set ключ=` (пустое значение). `--quick` такую просьбу рекомендацией **не
подменяет**: заказ с неисполнимой просьбой отказывает, пока Max не выберет другое. Сменили пункт — зависимые ответы сбрасываются; вернули
прежнее значение — они возвращаются.

Варианты с цифрами рекламы берутся из снимка `learn` на момент `studio new` (заказ хранит его SHA-256, копия — `state/learn/pins/`). Снимок
пропал → любая команда заказа отказывает с подсказкой `studio new --like <id>` (новый заказ на текущем снимке, с новой сверкой) — молча на
другой снимок заказ не переезжает.

## 3. Карточка и сверка с исполнителем

`studio card` строит план исполнителя **без записи**: статика/зум — `pack.plan_pack(write=False)` (тот же код, что `pack`), видео —
`vif_concepts.resolve_rows` + стоимость этапов. Затем сверяет: формат, пропорции, герой, сцена, эмоция, хук (id и точный текст), бренд,
модель (по `image_source`: `chatgpt_imagegen` / `gpt_image_2_5` / `gpt_image_2`) — для статики; рецепт, хук, герой, сцена, длительность,
пропорции — для видео. Расхождение = «✗» и карточку нельзя утвердить. Цены — из плана исполнителя (по подписке — «N картинок по подписке ·
0 кр.»). Для пака: если ось не даёт нужного числа вариаций — честный отказ с подсказкой. В карточке печатается **весь** текст, который будет
на креативе, включая подписи шаблона.

**Приписки (поправка Max 05.10, 20:43).** Если шаблон формата сам ставит приписку («Illustrative example», «Dramatization», «Actor
portrayal» и т. п.), карточка показывает её с «✗» и не утверждается: выберите другой хук/формат, либо **Max сам** решает, что формату она
нужна, — `studio set --order <id> --set disclosure=allow` (только его словами; `disclosure=none` возвращает запрет). Вычистка таких шаблонов
по умолчанию — отдельная задача (BRIEF-36).

После `go --sample` карточка показывает **«Ход заказа»**: образец и его батч (есть ли картинка), приложенная картинка и её проверка
текста, оценка картинки, ролик, оценка образца и согласие на пак — каждый пункт перепроверен с диска; оценка к изменённому файлу помечена
«не действует», и `next` зовёт оценить заново, а не согласовывать пак. Собственный батч образца не выдаётся за «другой спланированный образец».

Ворота в карточке (⚠): черновой текст концепта; пункты по рекомендации без подтверждения; прототипный трек; единственный проверенный голос
видео. Если образец уже спланирован раньше (тот же концепт и контролы), карточка пишет, готов ли его файл (физически на диске, а не только
в плане), — готовый образец не перегенерируется. После запуска пака карточка показывает его батч и кнопку.
Если тот же образец уже спланирован внутри **большего** несгенерированного батча (например, как вариация чужого пака), студия планирует
отдельный батч на одну картинку: кнопка образца никогда не покрывает чужие картинки. Кнопка образца и пака хранится в заказе — `studio card`
показывает её в `next` и позже (после частичной генерации — `status --batch`: N = оставшиеся).

## 4. Согласия (что к чему привязано)

| Согласие | Команда | Привязано к | Аннулируется |
|---|---|---|---|
| Карточка | `approve --card --evidence` | версии заказа и отпечатку плана исполнителя (промпт, точный текст, модель, контролы — без номеров AIF) | любая смена ответа (версия +1) |
| Образец | `go --sample` | требует утверждённую карточку той же версии и тот же отпечаток плана | — (после запуска заказ заморожен; новый — `new --like`) |
| Оценка образца | `review --v approve --evidence` | SHA-256 файла образца (PNG статики / MP4 зума) | файл изменился → пак не согласовать |
| Пак | `approve --pack --credits N --evidence` | отпечатку плана пака и сумме ≥ цены пака | смена версии; `go --pack` откажет, если план другой или дороже |

**Файл образца перечитывается с диска на каждом шаге** (оценка, согласие на пак, запуск пака): подменили, удалили, перерендерили или
приложили новую картинку — согласия, которые от него зависели, не действуют; оценка «rework/reject» снимает согласие на пак. Для зума ролик
сверяется с манифестом (хеш выхода, хеш исходной картинки, отпечаток спецификации). `go --sample` и `go --pack` срабатывают один раз на заказ.
`go --pack` для статики проверяет, что база пака — **ровно одобренный образец** (`pack.base_ref` = элемент образца), и что пак не дороже
согласованного. Сумма согласия — конечное неотрицательное число (по подписке — 0). Тратят только исполнители после кнопки Max:
`gen --confirm-images N` (квота подписки) или `gen --confirm-credits N` (кредиты Higgsfield).

## 5. Анимированная статика (Tixu) — подробности

С 08.10 движок локального зума — `perspective_v2`: картинка декодируется и масштабируется один раз,
субпиксельный `perspective` делает плавный push/breathe с выбранным якорем. Замер Claude из BRIEF-40a:
15 с, 1080×1920, 30 fps — около 7,2 с рендера против 23,5 с старого `zoompan4x`; это ориентир этой машины,
не гарантия времени. `manifest.json` хранит `engine` и `timings.render_s/qa_s/total_s`; контракт spec прежний.
QA в одном полном декодировании измеряет движение: `motion_roughness = mean|d2| / mean|d1|`,
где `d1` — ряд YAVG покадровой разности, `d2[i] = d1[i+2] - 2*d1[i+1] + d1[i]` (как в замерах брифа),
`motion_mean_diff`, `motion_max_d2`; отказ «рывки зума» — только если одновременно roughness > 0,25 и средняя |d2| > 0,15 (на почти плоской картинке отношение раздувает шум кодера). У breathe крайние кадры проверяются
на PSNR ≥ 40 дБ (`loop_psnr_db`; `inf` означает точное совпадение). Проверка цифровой тишины сохранена.

Пак рендерится параллельно: `min(4, число целей, max(1, cpu_count//4))` потоков; `STUDIO_RENDER_JOBS`
переопределяет число. Сначала проверяется выбранный в заказе `runs.renders[k].out`, включая каталог повторной попытки:
complete, spec, хеши записи и манифеста, целостность файла. Валидный результат используется повторно. Успехи сохраняются
в порядке целей даже при частичном сбое; вывод и результат содержат общее время и время каждой цели.
Для картинок пака студия предлагает `gen --parallel N`, где N = число картинок пака, но не больше 4 (решение Max 09.10.2026; было 2).
Прямой `gen` по умолчанию последователен; `--parallel 1..4` не меняет `--confirm-images N`. Intent и квота CP сохраняются до запуска,
unknown/failed или ошибка песочницы останавливает новые запуски; уже запущенные завершаются.
Картинки одного explore-заказа планируются по одной при любом `parallel`: ожидание общей блокировки
не растёт на всю очередь. Блокировка изменения согласия и повторная проверка перед отправкой сохранены.
`jobs --release` отказывает для активной отправки с живым PID; завершение процесса оставляет unknown до проверки.
Отмена до вызова исполнителя сохраняется в истории intent, но не расходует попытку. Ошибка сохранения результата
останавливает новые отправки; результаты соседей и возврат CP-квоты неотправленным обрабатываются отдельно.
Проблемы сохранения перечислены в `persistence_errors` и выводе команды.

Локальное сравнение без заказа и без `--confirm-local` (выход `bench_only`, временные файлы вне `factory/`):
`python creative_control/tixu_zoom.py bench --source <png> --engines perspective_v2,zoompan4x --duration 15`.
JSON содержит времена, плавность, PSNR и размер файла; для сравнения старого движка гейт движения только
измеряется, в обычном рендере он обязателен. `TEMP`/`TMP` для bench должен указывать вне `factory/`.

- Картинку рисует исполнитель статики, как и для обычного образца: `go --sample` планирует батч образца (по умолчанию ChatGPT по подписке,
  0 кр.) → кнопка → `gen` → `studio attach --order <id>` **без `--file`** — студия берёт картинку образца из реестра. `attach` копирует файл
  в заказ, проверяет пропорции (обрезать нельзя — уедет текст), считает SHA-256, прогоняет OCR против **всего** планового текста (включая
  подписи) и проверяет, что ни одно слово не уходит за край кадра при максимальном зуме (+5 % по центру). Текст не прошёл → ответ
  «картинка не годится» с причиной (каких слов нет, что лишнее, что уедет), `review --stage image --v approve` и `go --render` отказывают:
  новая генерация или другая картинка.
- Картинка из реестра берётся, только если её запись совпадает с планом этого заказа (батч, промпт, модель); ожидаемый текст — из плана
  заказа, а не из реестра.
- Запасной путь, если исполнитель по подписке недоступен: точный промпт завода из `studio card --json` (`sample.prompt`) рисуют в
  приложении ChatGPT, затем `studio attach --order <id> --file <оригинал png>` — те же проверки, в записи `origin: manual`.
- Размер ролика подбирается под пропорции картинки без обрезки и полей: ChatGPT рисует «9:16» как 941×1672 — ролик будет 1084×1926;
  точные 1080×1920 остаются как есть.
- `review --stage image` — Max одобряет картинку; `go --render` собирает спецификацию `tixu_zoom` из заказа и рендерит локально (0 кр.).
  Готовый ролик считается тем же, что оценивал Max, только если совпадают картинка на диске, спецификация (пересчитывается из заказа),
  манифест и хеш выхода. При расхождении у уже одобренного образца — отказ и повторное согласование;
  молча перерисовывать его нельзя. Для неодобренной цели создаётся новый рендер.
  «Без музыки» = цифровая тишина в дорожке, рекламе не мешает, прав не требует. Прототипный трек → файл помечен прототипом (не в рекламу).
- Пак: `go --pack` планирует батч вариаций (по выбранной оси) → кнопка → `gen` → `attach --variant <item>` по каждой → `go --render`.
- Higgsfield вместо подписки (`image_source=higgsfield`): тот же маршрут, кнопка — «Сгенерить (N кр.)» и `gen --confirm-credits N`.

## 6. Что студия не делает

Не тратит кредиты и не вызывает Higgsfield; не пишет в Meta/Drive/таблицы; не сочиняет текст; не создаёт концепты (угол досье без концепта
и механика конкурента — задача разработки / бриф CP); не меняет очередь хуков планировщика (данные `learn` показываются рядом с вариантами,
решает человек); не ведёт видео по фазам оплаты — после `go --sample` видео идёт по [video.md](video.md) (леджер, «go» на сумму, `submit` по
фазам, сборка), затем `studio attach --order <id> --file <итоговый mp4>` и `studio review` (оценка привязана к файлу). Принимается только
`.mp4` из папки **своего** запроса (`out-vif/video/<батч образца>/`), рядом с которым лежит `qa.json` сборки с `pass: true` для этого же
файла (путь, а если QA записал хеш — и хеш), сделанный после него (`python vif.py qa --render <папка>`), и который читается ffprobe с той же
конечной длительностью; чужой ролик или «ролик без QA» не приложить. Перед оценкой и согласиями ролик и его QA перепроверяются: файл
изменился после `attach` — оценка не принимается. Картинка из реестра тоже берётся только из папки своего батча.
**Пак видео студия не планирует**: после одобренного образца — новый заказ `studio new --like <id>` с одной изменённой осью (иначе база пака
перепланировалась бы заново и цена была бы занижена — Codex REVIEW-35-impl #3).

Коды выхода: 0 — ок; 3 — отказ с причиной (нет согласия, значение не исполнимо, расхождение, нет файла, пропал снимок данных заказа);
4 — ошибка данных/файлов.


## Approved custom character pack C23 (STU-20261006-001)

C23 / H172 / S19 is the explicitly approved possible-exposure hypothesis, mapped to dossier A17 and P3 entry mindset (casting ages are not segment-performance evidence).
The exact visible EN-US strings are `Your information may have been exposed without you even knowing.` and `Take the free check with PersProtect.`; brand PersProtect is on. No subheadline, testimonial or visible AI/example/disclosure label is added.
The headline is modal possibility, never a statement that this viewer is known to be breached.

Explicit selection, using the existing validated CLI/API (no order-JSON edits):

```sh
python factory.py studio options --order STU-20261006-001 --key pack_values --json
python factory.py studio set --order STU-20261006-001 --set pack_values=exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50 --json
```

V01 `exposure_woman_75` (woman 75 casting intent); V02 `exposure_man_75`; V03 `exposure_woman_40_50`; V04 `exposure_man_40_50`.
The list includes the sample first. Missing, duplicate, reordered, undersized or nonmatching lists refuse the card; axis and size alone cannot invent a cast.
Only persona varies for C23. Scene, hook/CTA, mild concern, natural realistic photo at home looking at a smartphone, beside-person readable text, composition, styling, brand and image-source intent remain frozen.
Card JSON includes `casting` (all four exact prompts/intents) and `frozen`; the text card prints the exact list and frozen fields. Sample is V01, subsequent plan preserves V02–V04 with one-factor attribution.
Local motion is whole-frame smooth breathe (+5% and back), 15 s, exact 1080×1920; nonexact 9:16 source ratios refuse attachment/specification rather than silently crop or select a different output size.

The selected music is Beautiful Dream, original-source SHA256 `3ccd950625b4278992809e597575cb1fd3ec27629199c4825d9a0e61959e3e0d`.
Set `music=source_sha256:3ccd950625b4278992809e597575cb1fd3ec27629199c4825d9a0e61959e3e0d`. This source binds to exactly one matching music-registry record; no substitute or silence is accepted.
Until the parent verifies and registers that source with approved paid-ad license evidence, the card shows a blocking check (not a production-ready claim). No music registry is edited by this change.
Source intent is **Codex built-in image_gen via ChatGPT subscription only**, 0 Higgsfield credits with subscription quota, not free money. The card is planning support, not a claim of an implemented native executor. Never follow a paid/API fallback or assume factory `gen` provides this native bridge.
All existing version-bound card approval, hash-linked sample/image review and separate full-pack permission remain mandatory. Development approval of the concept/list is not card or pack-production approval.

## Four approved STATIC packs — scoped planning support

C23 remains the possible-exposure concept (H172/S19). For a static order its card has no motion, music or duration; the historical animated C23 contract and music evidence gate are unchanged.
New draft hypotheses: C24/H090/S20 uses the same exact four single-person casts; C25/H121/S21 uses registered role-aware parent/adult-child pairs through the existing prompt builder; C26/S22 uses `editorial_contact_card`, no portrait. Brief approval is not card, sample, full-pack or advertising approval; no measured performance is inherited.

Create with `studio new --media static --basis concept:C24`, then explicitly `studio set --order <id> --set concept=C24` before setting the remaining fixed answers (this clears a stale deferred concept request in the existing flow). C25/C26 use the same sequence with their own IDs. Keep `--orders`, `--out`, `--state` isolated during rehearsal.

Exact ordered values, sample first:

```sh
python factory.py studio set --order <id> --set pack_values=exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50 --json
python factory.py studio set --order <id> --set pack_values=care_daughter_mother,care_daughter_father,care_son_mother,care_son_father --json
python factory.py studio set --order <id> --set pack_values=H090,H150,H074,H092 --json
python factory.py studio card --order <id> --json
```

C24: `image_source=chatgpt`, `format=character_text`, `ratio=9:16`, `hook=H090`, `persona=exposure_woman_75`, `scene=S20`, `emotion=mild_concern`, `brand=on`, `pack_axis=persona`, `pack_size=4`. Natural at-home photo, phone, character left/text right. Exact H090 question and approved CTA, no fake call log.
C25: same layout, source, ratio and branding; `hook=H121`, `persona=care_daughter_mother`, `scene=S21`, `emotion=caring_calm`. Daughter/son age intent 40–50 and mother/father age intent 75, seated together at a home table viewing the parent-held phone; both faces and required hands inside frame. This is a casting-combination comparison, not proof of one causal gender effect or a customer testimonial.
C26: `image_source=chatgpt`, `format=editorial_contact_card`, `ratio=9:16`, `hook=H090`, `scene=S22`, `brand=on`, `pack_axis=hook`, `pack_size=4`. Persona and emotion are not applicable. Semantic focus and linked bank heading vary together: phone number/H090; email/H150; home address/H074; combined personal profile/H092. Fixed card placement, headline above, CTA below; fields are redacted nontext graphic lines, never invented real personal data, search results, breach counts or scanner scores. JSON `editorial` prints all four exact prompts and focuses; `frozen` describes the comparison.

All visible copy is only the selected exact bank headline plus `Take the free check with PersProtect.`. Free check means known EMAIL breaches only, not phone/address/profile lookup; this is internal production guidance, not an unsolicited visible disclaimer. No automatic cosmetic choices or missing/reordered/duplicate values are accepted. Each bank hook retains its own angle/awareness metadata, distinct from the concept's common carrier angle.

Static target 1080×1920 is a nominal planning target; actual native dimensions and all text/composition remain subject to real image QA. No silent crop/stretch or geometry-guard relaxation. These are checked offline planning cards, not a new image acquisition executor. Codex native image_gen/subscription route intent is not proof that factory gen implements that bridge. No images, renders, music, paid/API calls, automatic approvals, Drive or Meta writes follow from planning.



## C27: first revised photographic serif design (2026-10-06)

C27 is a new authored draft contract; historical C23–C26 remain sealed, with no overwritten copy, controls or prompts.
Only the first revised design is implemented; the other three visual revisions are deferred. C27/H172/S23 uses the same
exact CTA and sample-first casting list: `exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50`.
No legacy buyer-pool membership or measured advertising performance is inferred from these opt-in casts.

Use `studio new --media static --basis concept:C27` or `studio new --media animated --basis concept:C27`, then
`studio set --order <id> --set concept=C27`, the fixed answers from `studio options`, and
`studio set --order <id> --set pack_values=exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50`.
The card is produced by the existing static planner for both media paths. C27 is not a video recipe.

The registered `brand.json` authored visual profile `exposure_fullframe_serif` is frozen in the effective snapshot and
card: full-frame photograph (not a split panel), large high-contrast serif headline lower-left in a reserved readable
zone, separate bottom CTA strip, face/phone unobscured; `text_side=bottom`, half-body subject within the full photo,
brand palette retained. Default Geist remains unchanged outside the declared profile. This specifies serif style,
not a verified font file or exact font-family claim. Audit binds the full profile to its registered concept and fixed
controls; arbitrary prompt, font, layout, model and ratio controls are not added. Screens have no readable invented UI.
The only visible copy is H172 and `Take the free check with PersProtect.`; PersProtect appears only in that CTA.

Animated C27 freezes 15s / breathe +5% whole-frame return / 30fps / 1080x1920. Top-level and frozen motion match.
Audio requires an explicit selection: no inherited Beautiful Dream, no auto-selected track or silence. Selected registry music is quoted with the unchanged local loudnorm -18 LUFS / -1.5 dBTP, fade-in 0s and fade-out 1s processing in top-level/frozen motion and the text card; no processing approval is inferred from track acceptance alone.
An explicit `--set music=none` supports the existing silent local-zoom path; a chosen registry track uses the unchanged
common license/prototype gate. TEST cards selecting none are not the user's production audio selection. Exact 9:16
source is required; no silent crop/stretch/padding. Static cards have no motion or audio fields.

Planning/card generation creates no images or video, no approvals and no paid/network calls. Genuine new sample,
card approval, sample SHA review, max-zoom text/crop QA and separate pack authorization remain required. Rejected old
originals must not be reused. Do not run `gen` or local render merely to demonstrate the card.

## Ревизия промпта заказа (с 06.10.2026)

У explore-заказа исполнитель ChatGPT и любые студийные изменения используют один OS lock заказа
(`core.state_lock` каталога `out-studio/<order>`). Для каждой картинки он удерживается от проверки согласия
через prepare, журнал и повторную проверку непосредственно перед отправкой до завершения `run_item`.
Команда, пришедшая во время генерации, сообщает «идёт генерация картинки N, согласие изменится после неё»
и ждёт до 10 с; при таймауте согласие не меняется. Ожидающие студийные команды проходят перед следующей
картинкой, после них исполнитель заново проверяет согласие. Все эти пути берут lock в порядке заказ → батч → registry.

Заказ хранит `prompt_rev`: новые заказы создаются с ревизией 2 (раздел QUALITY и запрет читаемого текста на реквизите, см. [statics.md](statics.md)); заказы, начатые до 06.10, поля не имеют и планируются ревизией 1 — их карточка, отпечаток плана и уже сгенерированный образец остаются действительными. Код: `studio.py:prompt_rev_of`.
