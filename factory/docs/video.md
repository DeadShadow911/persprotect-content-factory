# VIF — видео и смешанные заказы (`python vif.py …`)

## Анимационная история с маскотом (урок 16, волна 57)

Формат урока 16: вместо людей — маскот («я-персона» с болью пользователя), антагонист-символ проблемы и визуальная аллегория.
Сценарий строго по шагам: ложное убеждение → замкнутый цикл → прозрение → находка (продукт как способ увидеть, не исправление) →
новое состояние → мягкий призыв. Маршрут — `vif.py mascot-story` (`mascot_story.py`), пресеты — `presets/mascot_story.json` (шаги,
правила языка, три ложных убеждения из досье со строкой и цитатой, роли маскотов, модели видео, голос) и `presets/mascot_scripts.json`
(сценарии: `draft` пишет агент, `approved` — только словами человека).

```powershell
python vif.py mascot-story dna
python vif.py mascot-story scripts
python vif.py mascot-story approve --id A --reviewer Max --evidence "слова Max"
python vif.py mascot-story storyboard --id A --model kling3_0
python vif.py mascot-story storyboard --id A --draft --model seedance_2_5
python vif.py mascot-story animatic --id A --dest out-vif/mascot-l16/A
```

**Проверка сценария** (`scripts`): 120–180 слов; без заголовков, списков, эмодзи и «!»; без клинических слов, советов «you should»,
хайпа и обещаний; первое или близкое третье лицо; шесть шагов по порядку покрывают все предложения; в находке есть «увидеть / проверка» и
нет неотрицаемого «исправило»; последнее предложение — мягкий призыв с проверкой; линтер досье по каждому предложению (слово «free» —
только в призыве; «just» запрещён — так нашёлся черновик B); убеждение есть в досье на своей строке; три версии различаются убеждением,
ходом рассказа и линзой, общих слов меньше половины.

**Раскадровка** (только одобренный сценарий; `--draft` — просмотр): шаги → сцены маскота с подписями из самого сценария (работает без
звука), сцена длиннее клипа модели делится на равные части (Kling 3.0 до 10 с, Seedance 2.5 до 15 с), промпты клипов без текста в кадре,
промпт листа персонажа, оценка кредитов (сценарий A, 70 с: Kling — 140, Seedance 2.5 — 490). Ничего не отправляется: клипы — через
ворота завода по «go» Max.

**Бесплатный аниматик** (`animatic`): каждая сцена — карточка с подписью и маскотом-заглушкой, голос Microsoft (edge-tts, текст уходит
в сервис Microsoft), ffmpeg склеивает. Живой прогон 23.11.2026: `out-vif/mascot-l16/A/animatic-A.mp4`, 61 с, распознанная речь совпала со
сценарием на 100 % (`vif.py rescue diagnose --script`). Это черновик для оценки истории, не реклама.

## Спасение почти готового ролика (урок 14, волна 57)

Урок 14 — не шаблон, а набор приёмов: ролик вышел почти хорошо, плохо одно — губы, звук, голос или язык. Чиним только это.
Маршрут — `vif.py rescue` (`rescue.py`), таблица инструментов урока — `presets/rescue.json`: беда → инструмент → где взять → плюсы и
минусы → что у завода реально подключено (`available`: `local` · `higgsfield` · `manual`; проверено `models_explore` 23.11.2026).

```powershell
python vif.py rescue tools --problem lipsync
python vif.py rescue diagnose --video out-vif/podcast-l12/POD-7076ba019832/POD-7076ba019832-final.mp4 --script script.txt --save diagnosis.json
python vif.py rescue diagnose --video clip.mp4 --lips bad --occluded yes --asr asr.json
python vif.py rescue plan --problem lipsync --video clip.mp4 --diagnosis diagnosis.json --audio approved-voice.wav --save plan.json
python vif.py rescue plan --problem translate --video clip.mp4 --language es
python vif.py rescue extract --video clip.mp4 --dest clip.wav
python vif.py rescue clean --video noisy.mp4 --dest noisy.clean.mp4
python vif.py rescue mux --video silent.mp4 --music assets/music/sonilo_persprotect_classical_20261006.wav --music-db -10 --dest silent.music.mp4
python vif.py rescue mux --video clip.mp4 --audio new-voice.wav --dest clip.voice.mp4 --draft
python vif.py rescue check --before noisy.mp4 --after noisy.clean.mp4 --script script.txt
```

**Диагноз бесплатный** (ffmpeg + локальное распознавание речи): длина, кадр, склейки (`scene_threshold`), есть ли звук, речь по словам,
совпадение со сценарием (`script_min_match`), громкость речи и пауз, уровень шума (нижняя пятая часть пауз) и его ровность (разброс тихой
половины пауз: ровный шум около 1 дБ, живая тишина и музыка от 4 дБ, порог `steady_noise_spread_db`). Беды: `sound` (нет звука или тишина),
`clean` (фон между словами тише речи меньше чем на 24 дБ; ровный — сначала бесплатный шумодав, гуляет — дорожки), `lipsync` (человек сказал
`--lips bad` или речь расходится со сценарием — тогда сначала утвердить голос). Губы машина сама не оценивает. Порядок инструментов для
губ: лицо закрыто руками (`--occluded yes`) — Pixverse; есть склейки — Sync 3, Veed 2; одна сцена — Sync Pro 2, Sync 3. Длиннее 15 с —
отрезки не длиннее 15 с, граница по последней склейке внутри окна.

**План** — шаги `local` (готовая команда), `paid` (черновик запроса: модель, поля, параметры, как отправлять) и `manual` (адрес сервиса).
Платное завод не отправляет (`sends: false`, `credits_spent: 0`): запрос — после утверждения озвучки или голоса человеком, свежей котировки
и «go» Max на сумму. Sync Lipsync 3 в Higgsfield (`sync_so`) принимает ролик и звук в полях `input_video`/`input_audio`; консольная
отправка завода этих полей не знает, поэтому запрос отправляется через Higgsfield MCP (`generate_video` после `media_upload`). Sync Pro 2,
Veed, Pixverse, demucs — только fal/WaveSpeed (ключа нет); Adobe Podcast, Kling video-to-audio, Freepik, HeyGen — аккаунт человека.
Перевод: сначала дорожки (урок: переводить ролик без музыки), дубляж ElevenLabs, губы под новую речь, музыка обратно локально.

**Локально, 0 кредитов:** `extract` (WAV PCM16 48 кГц), `clean` (срез низа + шумодав + громкость; ровный шум и гул, не музыку), `mux`
(замена или подмешивание звука; картинка не укорачивается — короткая озвучка дополняется тишиной, короткая музыка зацикливается и затухает
в конце; в готовый ролик — только музыка из реестра со статусом `approved`, `prototype_only` — только с `--draft`). `check` после починки:
длина (±0,15 с, кроме перевода), кадр, склейки, звук не тишина, речь совпадает со сценарием.

Живой прогон 23.11.2026 (`out-vif/rescue-l14/`): подкаст урока 12 — 5 склеек найдены, речь 98 % по сценарию, бед нет; тот же ролик с шумом —
`clean`, фон ровный (0,8 дБ) → шумодав: шум −41,9 → −56,3 дБ, речь −23,5 → −23,9 дБ, `check` PASS; немой ролик → одобренная музыка,
23 с, `check` PASS (первая версия `mux` резала ролик до 15 с по длине трека — поймал `check`).

## UGC-история из нескольких клипов (урок 8)

`ugc-story` — отдельный маршрут билдера v6.4: только изображения на вход, точная речь в промпте и нативный звук.
Код: `ugc_story.py`, `ugc_timing.py`, `ugc_refs.py`, `ugc_prompts.py`, `ugc_assemble.py`; вопросы/постановки — `presets/ugc_story.json`.
Полный пример: [ugc-story-brief.json](examples/ugc-story-brief.json). Он готовит план с банковским текстом, но не является одобрением нового сценария.

```sh
# Из factory/. Локальные операции; генерации и котировки здесь нет.
python vif.py ugc-story interview --file out-vif/ugc-session.json
python vif.py ugc-story interview --file out-vif/ugc-session.json --answers out-vif/answers.json
python vif.py ugc-story plan --brief docs/examples/ugc-story-brief.json
python vif.py ugc-story package --file out-vif/UGC-<sha>/story-card.json --manifest out-vif/ugc-refs.json
# Только после слов Max: reviews.json = {"P001-seedance_2_0": <review из request-preview.json>, ...}.
python vif.py ugc-story package --file out-vif/UGC-<sha>/story-card.json --manifest out-vif/ugc-refs.json --reviews out-vif/reviews.json
python vif.py ugc-story video-qa --file out-vif/UGC-<sha>/production.json --clips out-vif/ugc-clips.json
python vif.py ugc-story assemble --file out-vif/UGC-<sha>/production.json --clips out-vif/ugc-clips.json --model seedance_2_0
python vif.py ugc-story assemble --file out-vif/UGC-<sha>/production.json --clips out-vif/ugc-clips.json --model seedance_2_0 --render
```

Интервью возвращает ровно один `question`, сохраняет ответы наперёд. Ключи Q1–Q8: `product`, `audience`, `concept`, `models`,
`speech`, `scale`, `references`, `recording`. Полный `--brief` проходит без вопросов; `decide` допустим для концепта, масштаба и съёмки.
`references: "missing"` оставляет `awaiting_references`; финальные промпты доступны только в `package` после проверки файлов.
`reference-plan` создаёт полный image prompt pack и зависимости части B. Q7 принимает `missing` либо объект `manifest`/`files`;
в `files` только `{type: "image", path: "…png", role: "CHARACTER"}`. Неизвестные поля и аудио/видео отклоняются уже на входе.

PersProtect всегда `web_service`, продукт — экран/UI. `product.promise` равен строке **первого экрана** выбранной `funnel` из
закреплённого снимка `diagnostic_quiz`; дата, SHA и экран сохраняются в карточке. Неизвестный первый экран (например `identity-a`)
блокирует маршрут. Герой — `synthetic_demonstrator`, основание — внутреннее `basis`, видимых приписок нет. Реплики — банк в ролях
`hook/body/cta` либо точный `speech.copy_approval` (`reviewer=max`, `copy` с полями `hook/story/cta`, SHA, evidence). Линтер и запреты
выдуманного опыта, отзывов, статистики и гарантий действуют и для разрешённой копии. `free` — только CTA.

Наблюдаемые ситуации аудитории: `desk_check`, `message_pause`, `evening_check` и совместимый угол досье. Три постановки:
`desk_demo`, `over_shoulder`, `phone_to_desk`; съёмка через плечо требует VO. Персона — из банка одиночных героев. Чувствительные
атрибуты зрителя и возрастной ярлык вместо ситуации не принимаются.

Режимы `speech.mode`: `short`, `split`, `voiceover`, `mixed`; каждый segment содержит `text`, `role`, `delivery` (`ON CAMERA`/`VOICEOVER`).
Конкатенация точно равна `speech.text`, включая пробелы. Смена режима только между предложениями, при VO губы закрыты. Инструкции
английские, речь не переводится. Другой язык Kling требует `language_risk: {reviewer: "max", accepted: true, evidence: "<решение>"}`
либо отдельно утверждённой адаптации.

Тайминг независим от L6: Kling 1–7 слов → 3 с, 8–9 → 4, 10–12 → 5, 13–14 → 6, 15–16 → 7, 17–19 → 8, 20–21 → 9, 22–24 → 10;
речь с 0:00. Явные `vocalization: "sigh"|"laugh"` и `vocalization_seconds` учитываются в общем лимите. Seedance reflective/natural/energetic
использует 1,8/2,1/2,4 слова/с (консервативные края диапазонов 1,8–2,7), вход/выход по 0,75 с, клип 4–15 с. Две модели имеют общий
Kling-совместимый сплит и разные промпты. Полный Seedance-промпт ≤2 000 символов, длина выведена в пакете. Переполнение дробит текст на
естественных границах; неделимая длинная фраза требует утверждённой адаптации. `short` не превращается в серию самовольно. Явная
`models[].duration` обязана совпасть с рассчитанной длительностью каждой части.

HF standard `kling3_0` принимает `start_image`, `duration/mode/sound/aspect_ratio`; лицо связывается первым кадром, Elements и отдельного
`negative_prompt` в снимке нет. Omni `kling_o3_image_reference` принимает `image_references`, без первого кадра, максимум четыре.
Seedance `seedance_2_0` принимает `image_references`, при необходимости `start_image`, и `duration/mode/resolution/generate_audio/aspect_ratio`.
`@Image/@Element` отвергаются: снимки не подтверждают назначенные имена. Неизвестная поверхность и `shots: "custom"` — `preview_only`
с причиной; HF `prompt/multi_prompt` не подтверждён. `ugc_prompts.custom_multishot` даёт локальный предпросмотр 3–4 шотов ≤10 с всего,
каждый промпт <512 символов, без одновременного `prompt`/`multi_prompt`. L6 и `voice-video` остаются самостоятельными маршрутами.

Контракт части B — манифест `version: 1`, `assets: [...]`, `clips: {"1": {...}, ...}`. Каждый asset:

- `id`, `file` (относительно манифеста или абсолютный внутри workspace), `sha256`, `role`, `subject`, `parts: ["*"]` либо номера частей;
- `controls` — наблюдаемые свойства, `preserve` — ключи этих свойств, `ignore` — исключаемые элементы;
- `origin: {source: "own:...", evidence: "..."}`; для реального лица ещё `real_person: true`, `permission_evidence`;
- `approval: {reviewer: "max"|"human", verdict: "approved", sha256: "...", evidence: "..."}`;
- `qa_file`, `qa_sha256` — отдельный артефакт содержательного осмотра.

Роли: `CHARACTER`, `CHARACTER BOARD`, `CHARACTER FACE`, `CHARACTER BODY`, `UI`, `START FRAME`, `WARDROBE`, `LOCATION`, `STYLE`, `INSPIRATION`.
QA содержит SHA изображения, `reviewer/evidence`, `status: "pass"`, непустые `observations`, `checks` с true для
`visible/sharp/anatomy/not_mirrored/no_extra_text/correct_version/unobstructed`, пустой `unresolved_details`. Для UI нужны `checks.exact_ui`,
`exact_text`; `controls.funnel` и `controls.screen_sha256` совпадают с карточкой. Первый кадр требует `checks.phone_ugc` и
`derived_from: {<character-id>: <SHA>, <ui-id>: <SHA>}`. PNG-декодирование не заменяет содержательный осмотр; агент не создаёт human-решения.

В каждом `clips.N`: `start_frame: {status: "OMITTED", reason: "..."}` либо `{status: "APPROVED IMAGE", asset: "frame-id", reason: "..."}`.
По умолчанию `references` выбирает character/UI. Больше двух файлов требует `extra_reason`. Standard передаёт только составной первый кадр
с lineage к masters и проверкой пропорции по файлу. Exact-first-frame для Omni остаётся preview. Приоритет: character/UI → первый кадр →
wardrobe/location → style → inspiration; равноприоритетный конфликт свойств одного subject останавливает пакет. Изменение файла, QA или
verdict отзывает допуск; нужны новая упаковка и review. Доски остаются masters, весь архив на клип не прикрепляется.
Для Extended нужна `CHARACTER BOARD` того же subject, `qa.checks.six_consistent_views: true` и у отдельного чистого якоря
`derived_from: {<board-id>: <board-SHA>}`. Каноническая доска перечислена в `continuity_masters`, даже когда прикреплён только face/character anchor.
Если дробление по лимиту символов увеличит масштаб до Extended, такой комплект также запрашивается до создания планов.

`recording.structure`: `continuous`, `montage`, `hook_inserts`, `action_progression`; отдельный B-roll включается только `broll: true`.
Каждая часть — отдельная генерация, вставки требуют VO и завершённой фразы до склейки. B-roll получает отдельный ID, те же референсы,
закрытые губы, нулевую речь и выключенный звук. Качество реального генератора требует просмотра.
Монтаж использует разные действия и состояния из `beats` пресета: establish/place/point/detail/finish; порядок можно задать
`recording.beats` (по одному уникальному ID на часть). Повтор названия/действия не засчитывается новым информативным шотом.

`production.json` содержит input map, masters, точную речь, настройки, промпт, длину, ограничения, фактический `request`, batch и хеши.
Запрос перекомпилируется на финальной границе; отличие payload, SHA или разрешения — отказ. План бесплатный (`quote_required`, цена null).
После review Max передать `--reviews`, затем обычные `python vif.py cost --batch out-vif/LESSON-<id>` и
`python vif.py submit --batch out-vif/LESSON-<id> --confirm-credits N` после отдельного согласия на актуальную сумму. N берётся из котировки.

`ugc-clips.json`: список `{id, path, sha256, qa_file}` в порядке одной модельной ветки. QA клипа: SHA файла, `reviewer/evidence`,
`request_sha256` из пакета, точные `speech/delivery`, true для `no_extra_speech/continuity/ui_exact/no_extra_text`; для речи ещё
`phrase_complete`, фактические `speech_start/speech_end` (конец строго до склейки). VO/B-roll требуют `visible_lips_closed`, B-roll —
`audio_silent`. `video-qa` проверяет медиа и человеческий осмотр, самостоятельно транскрипт не выдумывает. `assemble` режет каждую часть через 0,75 с после последнего слова (`speech_end` из QA): модель говорит быстрее плана, и без этого в первой сцене оставалось 2,3 с тишины. Допуск длины клипа 0,1 с: Seedance отдаёт N + 0,08 с. `assemble` использует
`vif_edit.talking_presenter`, проверяя порядок, длительности и звук, без дополнительного ending/приписок. `--render` проверяет длительность
и звук результата; `assembly.json` передаёт проверенную сборку в пост-продакшн.

### Референсы, QA и зависимости (часть B)

Сначала сплит и замок непрерывности; затем Quick-якорь или отдельная доска каждого персонажа, одобрение доски, чистые якоря,
отдельные looks/UI и только необходимые первые кадры. В `state_in/state_out` сохраняются поза, эмоция, руки, телефон и экран;
следующая часть продолжает физическое состояние предыдущей. Повторный `package` использует прежний batch и его журнал,
не заменяет `unknown` новым заданием. Изменения сохраняются отдельными `production-<sha>.json`; семейный индекс хранит связи
с прежними партиями и запрещает новую ревизию при неизвестном исходе. Семейство определяется продуктом, воронкой, аудиторией
и концептом внутри выбранного `--out`; для независимого производства используют отдельный корень выхода.

```powershell
python vif.py ugc-story reference-plan --file out-vif/UGC-<sha>/story-card.json --out out-vif/references
python vif.py ugc-story reference-status --file out-vif/references/plan.json --assets out-vif/references/assets.json
python vif.py ugc-story reference-batch --file out-vif/references/plan.json --assets out-vif/references/assets.json --node hero-board
# Только после согласия Max на число изображений; здесь показана команда, а не выдано разрешение:
python factory.py gen --batch out-vif/<AIF-batch> --confirm-images 1
python vif.py ugc-story reference-qa --file out-vif/references/plan.json --node hero-board --image out-vif/board.png --facts out-vif/facts.json --out out-vif/references
python vif.py ugc-story reference-approve --file out-vif/references/plan.json --assets out-vif/references/assets.json --node hero-board --image out-vif/board.png --qa out-vif/board-qa.json --decision out-vif/decision.json
python vif.py ugc-story reference-derive --file out-vif/references/plan.json --assets out-vif/references/assets.json --node hero-face --dest out-vif/face.png
python vif.py ugc-story reference-export --file out-vif/references/plan.json --assets out-vif/references/assets.json --dest out-vif/ugc-refs.json
```

`plan.json`, `board-qa.json` и другие имена выше — сокращения фактического `path`, который вернула команда; файлы автоматически
именуются `UGC-<действие>-<sha>.json`. `reference-batch` только готовит существующий `gen`-batch, по умолчанию ChatGPT по подписке,
0 кредитов. Доска — нативный landscape 3:2, Quick/look — 2:3. 16:9 для ChatGPT запрещён; альтернатива `--model nano_banana_pro`
создаёт обычный платный план с review, актуальной котировкой и отдельным согласием на сумму. План, зависимости и точная UI-копия
повторно проверяются на финальной границе. Для заполненного review используется `reference-batch --spec` с полем `request_review`;
повторная команда дополняет тот же batch и сохраняет журнал. UI импортируется из утверждённого
источника. Производные лица/тела — только локальные PNG-кропы, не генерация похожего человека.
При отсутствии исполнителя `reference-status` отдаёт все image prompts и `awaiting_references`; финальные видео недоступны.

Необязательный `reference-plan --spec refs-spec.json`:

```json
{
  "characters": [{"id":"maya","parts":[1,2],"origin":{"source":"own:synthetic","evidence":"fictional demonstrator"}}],
  "first_frames": {"1":"precise hand and screen placement"}
}
```

Несколько героев требуют непересекающихся `parts`, покрывающих весь сценарий; каждому создаётся собственная доска и стабильный ID.
Внешность берётся из выбранной персоны карточки. `looks` содержит `id/character/parts/description/approval`; доступные описания —
`plain blue shirt`, `plain white shirt`, `plain gray sweater`, `plain black shirt`, `plain green shirt`. `approval` описания:
`{reviewer:"max",sha256:<digest строки description>,evidence:<слова Max>}`. Сама картинка получает отдельный verdict по SHA.
Для UGC-референсов общий verdict, импорт и экспорт сверяют тип и сохранённый контракт одновременно
в плане и реестре, включая `effective_snapshot.ugc_image` и `ugc_reference_contract`. Удаление типа
или расхождение контрактов блокирует допуск. Импорт требует нового человеческого reviewer, непустого
reason и SHA просмотренного PNG; прежние reviewer/reason не переносятся на новое решение.
Базовая доска не меняется; отдельный look управляет одеждой только в назначенных частях, в остальных сохраняется базовый костюм. `ui_states`: `id/parts/exact_text/screen_sha256`; первый экран берётся из карточки. Иной экран требует
`approval` точного списка `exact_text` от Max, проходит линтер и сохраняет связь `first_screen_sha256` с исходной воронкой.
Каждой части соответствует ровно один UI-якорь. Телефон остаётся реквизитом; физических SKU PersProtect нет.
Общий Python-планировщик `ugc_images.physical_reference_plan(product, usage)` описывает шесть видов одного SKU и QA-контракт,
hero/detail как производные панели и отдельный packaging. Для PersProtect возвращает пустой список физических nodes и `partial`:
«У продукта нет физической версии; решение Max о decided_out требуется». Решение за Max не принимается.

`facts.json` имеет строго `{sha256, facts}`. Все ключи `facts` обязательны:
`identity: one|drift|second`, `anatomy: correct|invalid`, `mirrored: no|yes`, `duplicates: no|yes`,
`wardrobe: consistent|changed`, `visibility: clear|obstructed`, `capture: studio|phone|glossy`,
`version: exact|changed`, `views: correct|wrong`, `framing: correct|wrong`.
Это наблюдения критика/человека о реальном файле; произвольная проза запрещена и не попадает в промпт.
QA отдельно читает пиксели/размеры, OCR, шесть непересекающихся панелей и дубли. Стандартный layout: два высоких вида слева,
справа 2×2. `--panels` задаёт шесть pixel-box `[left,top,right,bottom]` с именами
`front_body/back_body/neutral_face/smiling_face/three_quarter/profile`. Минимальная сторона изображения — 256 px;
для кропов нужен non-interlaced PNG 8-bit. Иные форматы источника доски требуют предварительного экспорта в PNG.
На доске/лице/теле/одежде OCR не должен находить текст; UI/первый кадр допускает только точные строки UI. Для доски студия разрешена,
для первого кадра допустим только `capture: phone`. Технический PASS никогда не создаёт одобрение.

**Читаемый экран: один первый кадр на обе части (02.11.2026).** Билдер требует первый кадр, когда читаемый интерфейс должен стоять точно:
без кадра видеомодель рисует экран заново, а сборка требует `ui_exact`. Задание: `reference-plan --spec spec.json` с
`{"first_frames":{"1":"причина","2":"причина"}}`. Кадр генерируется один раз (`reference-batch --node frame-1`, затем `factory.py gen
--confirm-images 1`), тот же файл проходит QA и решение Max как `frame-2`, поэтому на стыке нечего совмещать. Промпт кадра с точным текстом
просит телефон на переднем плане шириной около трети кадра: при 15–26 % ширины кадра слова не читаются, от 30 % читаются (замер на экране
spam-b в кадре 720×1280). Файл экрана (`UI`, `operation: import`) делается заранее в виде настоящей страницы и несёт только строки снимка:
логотип и подписи дают отказ `exact_text`. Героя можно взять из своих кадров: `characters[].origin.source` = `own:…`, файл 2:3 проходит
тот же QA и решение Max. С утверждённым первым кадром Seedance получает только его (`start_image`), без `image_references`: лицо и экран уже в кадре,
смесь полей вживую не запускалась. Без кадра файл экрана описан в промпте словами («exact content of the phone screen»), а не служебными полями.
Звуки рук просятся только там, где руки чего-то касаются (не у `finish`, `point`, `detail`). У встроенного инструмента картинок нет поля размера: форма задаётся словами в начале промпта (без них кадр с референсами вышел 1199×1312).

`decision.json`: `{reviewer:"max",verdict:"approved",sha256:<SHA файла>,evidence:<слова Max>}`. Для настоящего лица в `origin`
обязательны `real_person:true` и `permission_evidence`. `visible_views` перечисляет подтверждённые виды; остальные считаются
синтетическим приближением. Для них decision дополнительно требует `synthetic_approximation:true`; это не доказательство
документальной точности. Кропы получают `lineage={board_sha256,panel,box}` и сверяются с точными пикселями доски.
После кропа нужны собственные QA и verdict. Изменение доски, QA или решения отзывает её и все зависимые файлы.

### Пост-продакшн собранной истории

```powershell
python vif.py ugc-story post-start --file out-vif/assembly.json --out out-vif/post
python vif.py ugc-story post-stems --spec out-vif/stems-import.json --out out-vif/post
python vif.py ugc-story post-voice --file out-vif/post/session.json --spec out-vif/voice-import.json --out out-vif/post/voice
python vif.py ugc-story post-translate-export --file out-vif/post/session.json --spec out-vif/target-speech.json --out out-vif/post/translation
python vif.py ugc-story post-translate-import --file out-vif/post/translation/pending-translation-<sha>.json --spec out-vif/translated-import.json --out out-vif/post/translated
python vif.py ugc-story post-music --file out-vif/post/translated-session.json --spec out-vif/music-import.json --out out-vif/post/music
python vif.py ugc-story post-subtitles --file out-vif/post/final-session.json --spec out-vif/captions-import.json --out out-vif/post/captions
python vif.py ugc-story examples
python vif.py lesson-hypothesis plan --lesson L8 --hook H001 --angle leaks --offer selected-funnel
python vif.py lesson-hypothesis report --lesson L8
```

Завод не обращается к ElevenLabs, Demucs/fal или HeyGen. Голос конвертируется с исходной речи вне завода; не предварительный TTS.
`voice-import.json`: `voice` (реальный файл), `source_asr` и `voice_asr` (пути JSON), `approval`:
`reviewer:max`, SHA голоса, evidence, `source:elevenlabs_speech_to_speech`, `voice_rights:true`, `uniform_voice:true`, `lip_sync:true`.
ASR каждого файла содержит `sha256`, `model`, `words:[{w,s,e}]`; запись должна относиться к реальным байтам файла, а не к сценарию.
Слова равны сценарию; длина отличается максимум на 0,05 с; начало/конец каждого речевого окна — максимум на 0,12 с.
Это технические допуски синхронизации, не доказательство качества голоса. При remux исходная аудиодорожка не используется.

`stems-import.json`: `source/speech/background/background_asr`. WAV для сравнения — PCM16 mono с одинаковой частотой/длиной
(рекомендуется 16 kHz). Проверяются RMSE суммы speech+background относительно source (≤max(8 PCM единиц, 2,5% RMS)) и пустой ASR фона.
В `voice-import.json` можно добавить `stems:{speech,background,background_asr,approval}`; approval фона — Max/SHA/evidence/
`no_old_speech:true`, голос дополнительно `speech_only:true`. Тогда сводятся только новый голос и проверенный фон.
Отсутствие распознанных слов само по себе не доказывает отсутствие тихой старой речи; прослушивание остаётся обязательным.

`target-speech.json` — `language`, `segments` только ON CAMERA в исходном порядке и с прежними ролями, точный `copy_approval` Max.
Экспорт пишет только говорящие фрагменты и pending-session; продолжение ведётся по ней. Музыка в этом состоянии запрещена.
`translated-import.json`: `export` (путь к результату экспорта), `imports:{<clip-id>:{file,asr,approval}}`. Здесь `asr` — объект
с SHA/словами/языком; approval — Max/SHA/evidence/`lip_sync:true`/`source_sha256` экспортированного фрагмента.
Все экспортированные части обязательны; VO сохраняется. Длительности повторно измеряются, порядок и новые смещения вычисляются
перед сборкой через `vif_edit`. Утверждение исходной речи не утверждает перевод. Полный смешанный сценарий снова проходит линтер.

Музыка: `music-import.json={music:<путь>,approval:{reviewer:max,sha256:…,evidence:…,rights:true}}`, добавляется после перевода.
Субтитры: `captions-import.json={asr:<путь JSON ASR финального видео>,approval:{reviewer:max,sha256:<SHA финального видео>,
evidence:…,text:<точный итоговый сценарий>}}`. Тайминги берутся из финального ASR, написание — из точной копии;
прожиг делает `vif_edit`, каждый cue проверяется OCR по области субтитров. SRT/ASS без проверки MP4 не засчитывается.
Внешние операции и реальное качество имеют `partial`; для монтажа нужны локальные ffmpeg/ffprobe, для OCR — Windows OCR.
Итог остаётся без production-одобрения до просмотра человеком.

`examples --file viewed.json` принимает только реальные файлы с SHA, источником урока, reviewer/evidence и наблюдениями.
По умолчанию все 24 примера `unavailable`, просмотрено 0; имена файлов не засчитываются. Гипотеза L8 сравнивает UGC с контролем
при одинаковых hook/angle/offer и требует сопоставимого среза. Без данных доверие/удержание — `not_measured`, CTR не заменяет доверие.

## Видео с утверждённым голосом: ведущий, эмоция, ASMR (волна 50, Seedance 2.5)

Маршрут роликов курса, сделанных 21.10.2026 и принятых Max: `vif.py voice-video`. Модель — Seedance 2.5 (`mode=omni_reference`):
первый кадр (`start_image`) + утверждённая озвучка (`audio_references`), липсинк и движение делает модель, речь до 30 с.
Рецепты: `presenter` (урок 2, UGC-ведущий), `emotion` (урок 6, эмоциональный хук), `asmr` (урок 4, без голоса, звук действия делает модель).

Голос делается вне завода и сначала утверждается Max: ElevenLabs Voice Library (клоны реальных людей звучат живее Voice Design) или
Voice Design; акустику комнаты добавлять монтажом (ffmpeg), не словами в описании голоса — Voice Design любое «микрофон телефона» делает
телефонной линией. В завод голос попадает только командой `voice add` со словами Max; план отказывает, если дубля нет в реестре
(`state-vif/voices.json`) или его байты изменились. Длина ролика = длина дубля (округление вверх), растягивать и обрезать речь нельзя.
Текст озвучки проходит линтер досье: последняя фраза с «free» считается CTA, ремарки ElevenLabs вида `[sighs]` в копию не входят.
Промпты — продолжение первого кадра: слова «same person / same face / identity» в них запрещены (это перенос личности, отдельное решение).

```powershell
python vif.py voice-video recipes
python vif.py voice-video voice add --file out-vif/demo-l2v2/oldman-short-trim.mp3 --name "Old Man short" --transcript "Same phone number, twenty-some years. Check your email free." --reviewer max --evidence "Max: голос утверждаю"
python vif.py voice-video voice list
python vif.py voice-video plan --recipe presenter --image character.png --voice "Old Man short"
python vif.py voice-video plan --recipe emotion --image frame.png --voice "Nana Margaret kitchen" --note "Already furious in the first second, then a sigh and a calm last line."
python vif.py voice-video plan --recipe asmr --image soap.png --hook "Getting spam calls? Check if your info was exposed"
python vif.py voice-video sheet --video out-vif/LESSON-xxxx/media/clip.mp4
```

Деньги — обычный путь адаптера уроков: план бесплатный (`quote_required`) → `request-preview.json` → review Max
(`reviewed_by: max`, `evidence`) → тот же `plan … --request-review <файл>` → `vif.py cost --batch …` (свежая котировка; 7 кр./с при 720p:
17 с = 119, 14 с = 98, 6 с = 42) → `vif.py submit --batch … --confirm-credits N --note "слова Max"` → `wait` → `fetch` → `sheet` и просмотр
человеком со звуком до показа. Живой путь до котировки проверен 21.10.2026 на трёх рецептах; отправка через `submit` этим маршрутом
ещё не делалась (ролики курса отправлены вручную через MCP теми же параметрами). Тесты — `tests/test_brief50_voice_video.py`.

## Эмоциональный хук (урок 6, волна 47)

UGC-ролик, где первые две секунды — сильная эмоция героя. Маршрут — `vif.py emotion-hook …`, каталог — `presets/emotion_hooks.json`
(содержимое закреплено хешем в коде, `emotion_hook.REVIEWED`: правленый JSON не станет прозой для генератора). Пять эмоций урока (плач,
злость, срыв, смех облегчения, ликование) в шести ситуациях PersProtect; подача от первого лица (селфи, одна рука держит телефон) или от
наблюдателя; ветка **без речи** (эмоция → видимое последствие → финал, «ни слова» в звуке) или **с речью** (1–2 строки контекста → месседж →
развязка-CTA). Финалы: успокоение, решение, контраст; положительная эмоция — только «решение», без экрана продукта и без обещанного результата.

Правила: герой — синтетический актёр, в брифе и карточке это записано (`hero`), на кадре никаких приписок; никогда не выдаётся за клиента и
не произносит отзыв. Все реплики и подпись — точные строки банка в своей роли: «free» только в развязке-CTA; первое лицо не говорит о герое
«he/she», наблюдатель не говорит «я/мой»; весь сценарий целиком проходит линтер досье. В кадре нет читаемого текста.

```powershell
python vif.py emotion-hook start --angle scammers
python vif.py emotion-hook lock --angle spam_calls --emotion breakdown --perspective first_person --speech none --ending calm --save card.json
python vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --context H007 --message H010 --resolution "Take the free check" --save card-talk.json
python vif.py emotion-hook keyframe --file card.json
python vif.py emotion-hook qc --file card.json --image frame.png --save qc.json
python vif.py emotion-hook video --file card.json --image frame.png --qc qc.json
python vif.py emotion-hook video-qc --file card.json --video clip.mp4 --save video-qc.json
python vif.py emotion-hook caption --file card-captioned.json --video clip.mp4 --qc video-qc.json --save caption.json
python vif.py emotion-hook verdict --file card.json --video final.mp4 --qc video-qc.json --value approve --reviewer Polina --reason "видел ролик целиком"
python vif.py emotion-hook verdict --file card-captioned.json --video captioned.mp4 --qc video-qc.json --caption-qc caption.json --value approve --reviewer Polina --reason "подпись и ролик целиком"
```

Порядок: карточка (`lock`) → первый кадр по подписке ChatGPT, 0 кр. (`keyframe` → обычный `gen` статики) → `qc` фактического кадра: критик
отдаёт только перечисленные факты (эмоция, сила, крупность лица, камера, интерьер, люди, читаемый текст, экран продукта, сцена, руки), статус
выводится из этих фактов, OCR (кадр без текста) и пиксельного размера 9:16 — ни одно слово критика в промпт не попадает → `video` собирает
I2V-запрос (`emotion_v1`: бит эмоции 0–2 с, последствие, финал, пауза 0,6 с; речь дословно или запрет слов) с `quote_required` и обязательным
`request-preview.json`: у урока 6 `visible_text` пустой, `spoken_text` — реплики карточки по порядку → **review Max этого запроса, свежая
котировка и отдельное согласие суммы** (`vif.py submit --confirm-credits N --note "слова Max"`; признак lesson-плана считается по полям под хешем
плана, удаление флага `lesson_adapter` согласие не снимает) → `video-qc` готового MP4: длина и 9:16 по ffprobe, факты критика по шести кадрам
(первый и последние сохраняются), OCR каждые 0,5 с по всему ролику и последний кадр, говорящий; ASR — тишина в немой ветке; в речевой —
WER ≤ 0,15 **и** каждая строка дословно на своём месте **и не выходит за своё речевое окно** карточки (`speech_spans`: окна считаются при
`lock` по числу слов выбранных строк, не быстрее 3,3 слова/с — иначе `lock` отказывает; финальный бит начинается вместе с сообщением; контекст
не раньше своего окна, ни одна строка не позже конца окна, допуск 0,8 с; закончить раньше можно; строка быстрее 4,5 слова/с — «скомкана»),
слова ASR — числа на шкале ролика (0 ≤ начало ≤ конец ≤ длительность, по порядку), речь не раньше 1,8 с, услышанное проходит линтер; нет
аудиодорожки — ASR не запускается, речевая ветка FIX FIRST. OCR обязан покрыть ролик: первый замер в начале, последний у конца, шаг не шире
0,5 с. Запись QC хранит факты, строки OCR, слова ASR и кадры критика (файлы с SHA): `caption` и `verdict` принимают её, только если статус
заново выводится из этих данных (рукой поставленный PASS, «pass» поверх прочитанного текста, один OCR-замер — отказ) → `caption` (только при
PASS этого же ролика, ffmpeg и лицензированный шрифт, перенос по словам; наложение записывается в `state/lessons/emotion-captions.json`:
исходник, его QC, подпись, SHA шрифта, фильтр, SHA результата) и его `qc` (каждый кадр читает ровно подпись, любые алфавиты; ролик без
записанного наложения отклоняется) → `verdict` человека на SHA финального
файла (естественность эмоции и структура урока); у карточки с подписью — с `--caption-qc`. `emotion-hook export` пишет в реестр `hook_id`
(основное сообщение или подпись) в `state-vif/registry.json`; `lesson-hypothesis report` читает и его (`--vif-state`). Ограничения: живой ролик не заказывался (нужен «go»
Max на сумму); OCR/ASR машинные, человеческий вердикт обязателен; L6.12 (18 роликов-примеров не скачаны) ждёт «да» Max на загрузку.

## Эмоциональный хук на Kling 3.0 (урок 6, вторая часть; волна 49)

Вторая часть урока 6 («Как сделать для своего продукта») — Kling 3.0 и гайд промптов урока (`presets/video/kling_prompt_guideline.md`,
закреплён SHA-256 в `kling_route.GUIDE_SHA256`). Та же карточка и тот же QC первого кадра, что выше, только модель другая:

```powershell
python vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --model kling3_0 --duration 11 --context H007 --message H010 --resolution "Take the free check" --save card-kling.json
python vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --model kling3_0 --duration 14 --shots auto --context H007 --message H010 --resolution "Take the free check" --save card-auto.json
python vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --model kling_o3_image_reference --duration 11 --context H007 --message H010 --resolution "Take the free check" --save card-omni.json
python vif.py emotion-hook video --file card-omni.json --image frame.png --qc qc.json --elements hero-front.png,hero-left.png
```

- **Модели** (схемы Higgsfield сняты только чтением 19.10.2026, `presets/video/kling-facts-2026-10-19.json`): `kling3_0` — I2V из
  проверенного первого кадра (`start_image`), одна сцена или **Auto** (теги `Scene N - S seconds :` в одном промпте); `kling_o3_image_reference`
  (Kling 3.0 Omni) — одна сцена с фото-элементами героя (`image_references`: кадр + 1–4 ракурса). Фото-элементы проходят общий шлюз референсов: собственное происхождение в реестре и решение человека, иначе план отказывает. **Custom** (`multi_shots` + `multi_prompt`
  на Omni) компилируется только для предпросмотра (`kling_route.request`): гайд запрещает отправлять `prompt` вместе с `multi_prompt`, а
  контракт Omni на этот счёт не снят — `video` с `--shots custom` отказывает.
- **Длительность из слов** (гайд §6, ≈ 2,4 слова/с): одна сцена — ровно табличное значение всех слов + ~2 слова на эмоцию до первой реплики;
  Auto/Custom — сцена на реплику, длительность каждой по её словам, ролик = сумма (≤ 6 сцен / 15 с). Больше 36 слов — отказ. `lock` называет
  нужную длительность. Речь — строки английского банка (язык липсинка Kling; русского Kling не умеет); другой текст — отказ.
- **Промпт по гайду**: якорь первого кадра без пересказа, одно действие на сцену, реплики `[Hero|Observer: тон эмоции]: "строка банка
  дословно"` (пунктуация строки управляет подачей), одно движение камеры, эмбиент и политика музыки, базовый негатив гайда строкой
  `Exclude: … Negative prompt: …` (поля негатива у Kling в Higgsfield нет), закрывающие ограничения последними. `kling_route.self_check`
  проверяет длину (2500 / 512 на сцену), длительность каждой сцены, одно движение камеры, метки и дословность реплик, аудио, негатив,
  порядок ограничений; провал — отказ плана.
- **QC видео**: в мультисценах склейки разрешены, но комната (`same_room`) и герой (`same_hero`) должны остаться теми же. Запись QC до волны 49 (без `same_room`) принимается: её `single_shot` уже означал «без склеек и смены комнаты». Финальная проверка плана сверяет промпт, параметры, медиа и карточку: поля Custom на плане одной сцены и `kling_v3` без карточки и QC — отказ.
- **Элементы**: видео-элемент 3–8 с проверяется по длительности и отклоняется с причиной — Kling в Higgsfield видео-референсы не принимает
  (они есть у Seedance 2.0). Карточки Kling, заблокированные до волны 49 (без `shots`), проверяются по старому контракту и собираются
  прежним промптом `emotion_v1`.
- Деньги и проверки — как у урока 6 выше: `quote_required`, review Max точного запроса, согласие суммы, `video-qc` готового ролика, вердикт.

## Стили Soul 2.0: пресеты стилизации картинок (волна 47, L1.24)

Пресеты стилизации генераторов изображений на Higgsfield — 33 стиля Soul 2.0 (`style_id` модели `soul_2`), каталог и схема сняты только
чтением 19.10.2026 (`presets/higgsfield-soul-styles-2026-10-19.json`). `style-preset image-plan` планирует текстобезопасную подложку персоны и
направления в выбранном стиле (текст кладётся потом локально); стиль не совмещается с картинками-референсами; пропорции завода — 1:1 и 9:16 (4:5 в
схеме нет). Дальше — котировка, review Max точного запроса и согласие суммы, как у любого платного lesson-плана.

```powershell
python factory.py style-preset image-list
python factory.py style-preset image-plan --file soul.json
```

## Пресет Canvas: котировка, отправка, результат (BRIEF-44b, L1.24)

Живой прогон 09.10.2026 по go Max (`HIGGSFIELD-FACTS-execute_preset-live-2026-10-09.json`): 1 с × 4 fps × 1k списали ровно 8 кредитов —
формула `credits = (end − start) × target_fps × perFrameByResolution[resolution]` подтверждена (`unitScale` не делитель), транспорт —
`execute_preset → job_ids`, `jobs_wait → result_url`, скачивание → SHA-256. Эти факты зашиты в `lesson_presets.py`: план теперь **priced**,
другие пресеты каталога по-прежнему `needs_schema_snapshot` (нужен собственный снимок схемы, маршрут тот же).

```sh
python factory.py style-preset list
python factory.py style-preset plan --file preset.json
python factory.py style-preset submit --plan out/PRESET-1a2b3c4d5e6f --confirm-credits 96 --evidence "Max: go, 96 кредитов"
python factory.py style-preset merge --plan out/PRESET-1a2b3c4d5e6f --file response.json --for-attempt a1
python factory.py style-preset merge --plan out/PRESET-1a2b3c4d5e6f --file wait.json
python factory.py style-preset fetch --plan out/PRESET-1a2b3c4d5e6f
python factory.py style-preset review --plan out/PRESET-1a2b3c4d5e6f --verdict approve --reviewer Max --evidence "смотрел целиком, подходит"
python factory.py style-preset status --plan out/PRESET-1a2b3c4d5e6f
```

`submit` требует сумму, **равную котировке**, слова человека и не работает в unattended; он перепроверяет источник (SHA, одобрение),
регистрирует попытку в `jobs.json` **до** отправки и пишет точный запрос `mcp-request.json` — его выполняет Claude через MCP (`execute_preset`),
ответ (`job_ids`) заносится `merge --for-attempt` (только `{"job_ids": […]}` и только в открытую попытку), ответ `jobs_wait` — `merge` без
попытки: он описывает уже привязанный job, нового никогда не привязывает, чужой UUID отклоняется. Пока исход попытки неизвестен, повторная отправка
отказывает (`attempt refused`). `fetch` скачивает, пробует ffprobe и считает SHA (`media.json`, права `own_generated`); `review` — отдельный
человеческий вердикт на байты результата, в форме, которую `plan` принимает как `source.review` следующего прохода. Ничего не тратится без
`submit`; план и `status` бесплатны. Тесты — `tests/test_brief45.py::Canvas45` (fake-транспорт), `tests/test_fix40b*.py`.

## Постановка аватара и fal.ai (BRIEF-44, офлайн)

```sh
python vif.py avatar draft --angle spam_calls --speaker neighbor --setting podcast --save out/avatar-draft.json
python vif.py avatar quiz --save out/avatar-answers.json
python factory.py fal models
python factory.py fal plan --file out/fal-request.json
python factory.py cfg sweep --file out/fal-request.json
python factory.py fal status --batch out/FAL-BATCH
python factory.py fal submit --batch out/FAL-BATCH --confirm-usd 0.60 --evidence "Пример слов Max; не разрешение"
```

`avatar --setting` принимает `podcast`, `stage`, `interview`, `workspace`. Выбор сохраняется через
`not sure → select-speaker → approve → stage`; видимый текст/речь проходят запрет выдуманной профессии,
квалификаций, регалий, медиа-появлений и отзывов. Декорация не является заявлением о биографии героя.
`--save` преобразуется в Path; JSON сохраняется всеми действиями avatar.

`fal_provider.py` — офлайн-адаптер Reve text-to-image, FLUX Krea и Kling text-to-video с `cfg_scale`.
`presets/fal.json` хранит локальные схемы, endpoints и прайс USD: исходные цены **null**, план — `quote_required`.
Схемы не проверены живым API. Для запуска нужны проверенный прайс/схема, ключ и отдельный живой прогон по go Max;
реальный сетевой транспорт в этой волне не установлен. Команда submit поэтому безопасно отказывает даже с ключом.
Тесты передают функцию fake-транспорта и явно тестовую цену; это не рыночная котировка.

Минимальный запрос: `{"model":"kling","prompt":"A synthetic adult standing still. No text.",
"textless":true,"params":{"aspect_ratio":"9:16","duration":"5","cfg_scale":0.5}}`.
Модели `reve`/`krea` выбираются тем же полем; их допустимые параметры показывает `fal models`.
Прямые copy-строки должны происходить из банка. Это text-only схемы: любые входные media/identity refs отклоняются,
не передаются скрыто. Правило own + human для identity остальных маршрутов сохраняется.

`request-preview.json` содержит точные запросы для человека. Подтверждённые reviews передаются массивом
`request_reviews` в новый входной JSON и перепланируются; агент не заполняет evidence за человека.
`cfg sweep` создаёт три позиции low=0.25, mid=0.5, high=0.75 с одним промптом. Каждая требует своего review.
Финальный `provider_request.validate` проверяет фактически передаваемый payload; изменение схемы/промпта/цены
требует нового плана. Сумма согласуется отдельно и целиком. USD не смешиваются с кредитами Higgsfield.
Журнал `fal-attempts.json` фиксируется перед транспортом; timeout/неразобранный ответ → unknown с удержанием суммы,
повтор индекса запрещён. Сообщения транспортных исключений не пишутся в журнал, чтобы не раскрыть ключ.
Ключ читается только из `%USERPROFILE%\.nexpanse\fal.json`, поле `api_key`; токены окружения и репозитория игнорируются.
Статус автоматического исполнения — `partial`, `execution_blocker: provider_key_required`, пока нет живого прогона.

Для агента-оператора (Claude Code, Codex, Hermes). Сверено с кодом 04.10.2026.
Запуск: из `C:\Users\Max\ai-stack\nexpanse\factory`, `python vif.py <команда>`, `PYTHONIOENCODING=utf-8`.
VIF — надстройка над статическим заводом: статику планирует тот же `factory.py plan`, видео — свои модули `vif_*.py`.
По умолчанию пишет только в `factory/out-vif/` и `factory/state-vif/` (флаги `--out`, `--state` есть у всех 21 подкоманды).

## Команды раздела (полные вызовы, из папки `factory/`)

```sh
python vif.py recipes list                                                    # рецепты и их статус
python vif.py queue --json                                                    # очередь заказов и батчей
python vif.py brand                                                           # бренд-палитра и хеши Geist
python vif.py order "video 2 recipe=faceless_voiced_montage duration=15 axes=hook; budget=40" --dry
python vif.py plan --concept C01 --recipe ugc_presenter_sandwich --vary hook --n 2 --budget-credits 40 --dry
python vif.py audit --batch out-vif/video/VIV-20261004-001
python vif.py preflight --batch out-vif/video/VIV-20261004-001 --outputs VIV_001
python vif.py ledger show
python vif.py cost --batch out-vif/video/VIV-20261004-001                     # котировка, без трат
python vif.py submit --batch out-vif/video/VIV-20261004-001 --outputs VIV_001 --budget-name C01-ABC   # ПЛАТНО, только по «go»
python vif.py wait --batch out-vif/video/VIV-20261004-001
python vif.py status --batch out-vif/video/VIV-20261004-001 --json
python vif.py recover --batch out-vif/video/VIV-20261004-001                  # после кода 7; --adopt — только ровно один кандидат
python vif.py release --batch out-vif/video/VIV-20261004-001 --index 3 --note "<что и когда проверено>"
python vif.py fetch --batch out-vif/video/VIV-20261004-001
python vif.py assemble --batch out-vif/video/VIV-20261004-001 --output VIV_001
python vif.py qa --render out-vif/video/VIV-20261004-001/renders/VIV_001 --asr
python vif.py asr --media out-vif/video/VIV-20261004-001/renders/VIV_001/VIV_001.mp4 --dest asr.json
python vif.py timeline --template montage --inputs inputs.json --dest out-vif/manual/edit1     # ручной монтаж (только legacy)
python vif.py render --timeline out-vif/manual/edit1/timeline.json
python vif.py package --renders out-vif/video/VIV-20261004-001/renders/VIV_001 --dest out-vif/package/C01 --title C01
```
Номера заказов, батчей и output в примерах условные — бери из вывода `plan`/`order` и `status`.

## 0. Пять правил, которые нельзя нарушать

1. **Деньги тратят только `submit` (и `recover --adopt`, который фиксирует уже созданную задачу).** Все остальные команды бесплатные.
   `cost` и `status` бесплатные, но `cost` ходит в Higgsfield CLI (`model get`, `generate cost`).
2. **Без леджера отправки нет.** `ledger init --cap N --note "<кто разрешил>"` делается один раз на каталог `--state`. Новый `--state` — новый леджер со своим cap: не заводить его, чтобы обойти общий лимит. Поднять cap можно только с `--allow-raise --note`. Каждое `init`, `set-cap`, `budget add` и `submit` делается только по явному «go» Max на этот шаг. Текст его разрешения записывается в `--note` / `--approval`.
3. **Код 7 (unknown) — повторный `submit` запрещён.** Дальше только `recover`, потом `recover --adopt` или `release` с доказательством. Подробно — §6.6.
4. **Концепт-видео отправляются по одному output в порядке `outputs.json`.** Следующий output можно отправить, только когда у всех предыдущих скачаны медиа, собран рендер и в QA technical, copy и text стоят PASS. Иначе код 9.
5. **Рендеры preflight (PREVIEW) никогда не выдавать как результат.** `qa` и `package` их отклоняют с кодом 4.

Код: `vif.py:main`, `hf_cli.py:submit_batch`, `vif_ledger.py`, `hf_cli.py:phase_gate`.

## 1. Окружение

| Что | Как ищется в коде | Что сделать |
|---|---|---|
| Python 3.11, только stdlib | — | `C:\Users\Max\tools\python\cpython-3.11.16-…` уже в PATH |
| **ffmpeg / ffprobe** (нужны libass, libx264, zoompan, loudnorm, blackdetect) | **Только через PATH**: голые `"ffmpeg"`/`"ffprobe"` в `subprocess` (`vif_edit.render`, `hf_cli.ffprobe/decodes`, `vif_qa`, `vif_assemble._offline_ffmpeg`, `textcheck`), `shutil.which` в `vif_asr.py` и `vif_qa.qa_video`. Переменной окружения с путём нет | В оболочке Claude Code/Codex ffmpeg в PATH **нет**. Добавить перед работой: PowerShell `$env:Path = "C:\Users\Max\AppData\Local\hermes\tools\ffmpeg-9.0.1-win32-x64\bin;" + $env:Path`; bash `export PATH="/c/Users/Max/AppData/Local/hermes/tools/ffmpeg-9.0.1-win32-x64/bin:$PATH"`. Сборка n9.0.1 проверена: libass и libx264 есть |
| **Higgsfield CLI** (`higgsfield`, проверен 1.1.26) | `hf_cli.cli_prefix()`: env `VIF_HF_CLI` — JSON-список argv (`["python","fake.py"]`) или путь к exe; `VIF_HF_CLI=__disabled__` запрещает любой вызов (CliError → код 3); иначе `shutil.which("higgsfield")`. **npm-обёртка `.cmd`/`.bat` никогда не вызывается** (`_unshim`): cmd.exe режет аргумент с переводом строки — у многострочного видео-промпта пропадали `--duration` и `--json`, котировка приходила текстом «22.5 credits» за другой запрос (живой прогон 09.10.2026); завод сам подставляет `node …/node_modules/@higgsfield/cli/bin/higgsfield.js` рядом с обёрткой, а без него отказывает | В PATH этой машины `higgsfield` — обёртка `%LOCALAPPDATA%\hermes\bin\higgsfield.CMD` (node-сборка Hermes), конфиг и токен — `C:\Users\Max\.config\higgsfield\`; `node` есть в PATH, так что платный путь работает без `VIF_HF_CLI`. Для всего офлайн (план, аудит, preflight, монтаж, QA) держать `VIF_HF_CLI=__disabled__` |
| uv + faster-whisper (ASR) | `vif_qa.run_asr`: `uv run --no-project --with faster-whisper python vif_asr.py <media> <out> small`; модель `local_files_only=True`, язык en, CPU int8 | `uv` в PATH (`C:\Users\Max\tools\uv`). Модели `Systran/faster-whisper-small` и `base` лежат в `~/.cache/huggingface/hub`. Пакет faster-whisper uv берёт из своего кэша, при пустом кэше нужна сеть. Таймаут 1800 с |
| OCR (text-QA концептов) | `textcheck.ocr` → `powershell … ocr_windows.ps1` (Windows.Media.Ocr en-US) | Windows. Если OCR нет, text = UNVERIFIED |
| Шрифты | Концепты: Geist из `factory/assets/fonts/` (3 файла, хеши в `vif_brand.FONT_HASHES`). Legacy: Arial из `C:/Windows/Fonts` | `python vif.py brand` проверяет хеши Geist |
| node | В `vif_*.py` и `hf_cli.py` не используется (grep пуст) | Для VIF не нужен. Node в `hermes\tools` — для других слоёв |

Без ffmpeg: `render` → код 3 («ffmpeg render unavailable»), `qa` → все пять статусов UNVERIFIED и код 4, `fetch` отклоняет файлы, `asr` и `timeline` падают с трейсбеком.

## 2. Модель: что есть что

```
заказ ──plan/order──► out-vif/requests/REQ-…/plan.json + батчи + state-vif/queue.json
   статика: out-vif/static/AIF-…/batch.json   (factory.py plan --prefix VIF: гардрейлы, линтер досье, кап)
   видео:   out-vif/video/VIV-…/batch.json    (kind "vif_gen": одна платная задача = один этап рецепта, DAG зависимостей)
──cost──► котировки (бесплатно) ──submit──► jobs.json + raw-cli/ + state-vif/ledger (резерв → committed/released/unknown)
──wait──► статусы задач ──fetch──► media/ + media.json (ffprobe + полный декод; у статики — factory.py results+ingest)
──assemble──► renders/<VIV_NNN>/: timeline.json → <id>.mp4 1080×1920 → qa.json + contact.jpg
──qa [--asr] [--review]──► пять статусов ──package──► manifest.json + gallery.html + zip
```

| ID | Формат | Откуда |
|---|---|---|
| Заказ | `REQ-ГГГГММДД-NNN` или свой `request_id`/`id=` (3–64 символа: `[A-Za-z0-9_-]`) | `vif_plan._next_id` |
| Видео-батч | `VIV-ГГГГММДД-NNN` | `out-vif/video/` (у dry — внутри `out-vif/dry/REQ…/video/`) |
| Статик-батч | `AIF-ГГГГММДД-NNN`, элементы `VIF_NNN_v1_9x16` | статический планировщик |
| Видео-output | `VIV_NNN` — сквозной счётчик `state-vif/vif_counter.json` (у dry начинается с 1) | `_video_counter` |
| Этап (item) | `VIV_NNN.<stage>`; несколько копий — `broll1…`, `insert1…3` | `stage_jobs`, `concept_jobs` |
| Резерв леджера | `<batch_id>#<index>#<8 hex>` (на каждую попытку новый) | `submit_batch` |

Два пути планирования видео:
- **Legacy-заказ** (`plan --request`, `order`): рецепт и ось вариаций; хук берётся из ранжированного банка, текст строит `make_copy`.
- **Концепт** (`plan --concept` / `--from-file`): замороженный снимок `persprotect.video-effective/v1`; формула концепта задаёт порядок битов; однофакторные дети с `changed/locked`; гейт копии по хешу; повторное использование оплаченных этапов. Флаг `concept_bridge: true` в batch.json включает все строгие проверки.

Код: `vif_plan.py:plan_request`, `vif_plan.py:plan_concepts`, `hf_cli.py:load_gen_batch`.

## 3. Все подкоманды

`vif.py` собирает CLI из `build_parser()` и трёх регистраторов: `vif_exec.register`, `vif_edit.register`, `vif_assemble.register` (`vif.py:full_parser`). Ошибка argparse → код 3. Всего 21 подкоманда.

| Команда | Флаги (кроме `--out/--state`) | Что делает | Пишет | Деньги / сеть | Коды |
|---|---|---|---|---|---|
| `plan` | ровно одно из `--request F` / `--concept C01` / `--from-file F`; `--recipe`, `--vary`, `--n` (1), `--change axis=v` (повторяемый), `--budget-credits`, `--dry`, `--research <file\|none>` | план заказа | `requests/` или `dry/`, батчи; без `--dry` — ещё `queue.json` и счётчик | нет | 0 · 3 отказ (в т.ч. блокировка у концепта) · 4 таймаут блокировки (legacy) |
| `order "<текст>"` | `--dry`, `--research` | короткая строка чата → legacy-план | как `plan` | нет | 0 · 3 · 4 |
| `recipes [list\|import]` | `--file`, `--dest`, `--research`, `--json` | список рецептов / импорт исследования | `import` пишет `presets/video/recipes_research.json` (или `--dest`) — **меняет пресеты** | нет | 0 · 3 |
| `queue` | `--json` | очередь заказов и батчей | — | нет | 0 |
| `brand` | — | снимок палитры бренда и хеши 3 файлов Geist | — | нет | 0 · 4 (шрифт отсутствует или изменён, палитра не совпадает) |
| `audit` | `--batch` | гейт копии + семантический аудит концепт-плана | — | нет | 0 pass · 2 конфликты |
| `ledger init\|show\|set-cap\|budget add` | `--cap`, `--note`, `--allow-raise`, `--name`, `--credits`, `--approval`, `--json` | леджер расходов | `state/ledger/` | нет | 0 · 3 нет аргументов · 6 BudgetError |
| `cost` | `--batch` | гейт копии; у концепта — прогноз DAG (новые/переиспользованные этапы); котировка готовых к отправке этапов | `args/*.json`, `state/schemas/` | **CLI, бесплатно**: `model get`, `generate cost`. У dry-концепта CLI не вызывается | 0 · 3 |
| `submit` | `--batch`, `--phase L`, `--outputs ids`, `--index i,j`, `--limit N`, `--budget-name`, `--override-order --note` | **платная отправка**, по одному этапу за раз | `jobs.json`, `raw-cli/`, леджер, `queue.json` | **КРЕДИТЫ** | 0 · 3 · 4 · 6 · 7 · 8 · 9 · 10 · 12 |
| `wait` | `--batch`, `--phase`, `--outputs`, `--index`, `--timeout` (600), `--interval` (5) | опрос `generate get` | `jobs.json`, `queue.json` | CLI, бесплатно | 0 · 3 · 4 · 7 · 8 · 9 · 11 |
| `recover` | `--batch`, `--adopt` | разбор оборванных попыток | `jobs.json`, леджер | CLI `generate list/get`; `--adopt` фиксирует расход | 0 (смотреть вывод) · 3 · 4 |
| `release` | `--batch`, `--index N` (обяз.), `--note` (обяз.) | доказанное отсутствие задачи → индекс снова можно отправить | `jobs.json`, леджер | нет | 0 · 3 |
| `fetch` | `--batch`, `--phase`, `--outputs`, `--index` | видео: скачать и проверить медиа; статика: `factory.py results` + `ingest` | `media/`, `media.json`, `state/assets/` | скачивание по https (не Higgsfield API) | 0 · 4 · 7 · 8 · 9 · 10 · 11 |
| `status` | `--batch`, `--json` | статус этапов | **может освободить «осиротевшие» резервы в леджере** (`reconcile_orphans`) | нет | 0 |
| `assemble` | `--batch`, `--output ids` (по умолчанию все) | медиа → ASR → timeline → рендер → QA | `renders/<id>/` | нет | 0 все PASS · 4 иначе (у концепта без human-ревью всегда 4) |
| `timeline` | `--template talking_presenter\|montage\|chat\|text_motion\|living_static`, `--inputs F`, `--dest D` | timeline.json из ручного inputs.json (legacy) | `D/timeline.json` | нет | 0 · трейсбек при ошибке |
| `render` | `--timeline F`, `--dest` | timeline.json → mp4 | каталог таймлайна | нет | 0 · 3 |
| `qa` | `--render D`, `--asr`, `--review F` | QA рендера, затем привязка хешей (`bind_qa`) | `qa.json`, `contact.jpg`, `asr_final.json`, `ocr_frames/` | нет | 0 pass · 4 fail / рендер preflight |
| `asr` | `--media`, `--dest` | слова с таймингом (faster-whisper) | `--dest` JSON | нет | 0 · трейсбек |
| `package` | `--renders d1,d2`, `--dest`, `--title`, `--statics a.png,b.png` | пакет выдачи | `dest/` + zip | нет | 0 · 4 (передан рендер preflight) |
| `preflight` | `--batch`, `--phase`, `--outputs`, `--fixtures F` | офлайн-превью вёрстки концепта с OCR | `batch/preflight/PREVIEW-xxxxxxxx/` | нет | 0 все text PASS · 4 |

Код: `vif.py:build_parser`, `vif_exec.py:register`, `vif_edit.py:register`, `vif_assemble.py:register`, `vif_audit.py:cmd_audit`.

## 4. Legacy-заказ: статика + видео

### 4.1 JSON-заказ (`plan --request req.json`)
```json
{"request_id": "REQ-MAX-001", "title": "…", "budget_credits": 40, "batch_size": 12, "notes": "",
 "outputs": [
  {"media": "static", "count": 6, "angle": "spam_calls", "awareness": "UA", "ratios": ["1:1", "9:16"]},
  {"media": "video", "count": 2, "recipe": "faceless_voiced_ui_montage", "angle": "spam_calls", "awareness": "PA",
   "duration_s": 20, "ratio": "9:16", "variation_axes": ["hook", "persona"], "reference_ids": ["guardio:1478237027655533"]}]}
```
| Поле | Правило (`normalize_request`) |
|---|---|
| `batch_size` | целое 1..12, по умолчанию 12; делит **outputs**, не этапы |
| `budget_credits` | число ≥ 0 или нет. Батчи по порядку копят оценку; тот, что не влезает, получает `over_budget` |
| `count` | целое 1..1000 на строку |
| статика | `angle, format, awareness, ratios, persona, style, hook_id, model` → флаги `factory.py plan --spread --n K --prefix VIF` |
| видео | `recipe` (обяз.), `angle, awareness (UA/PA/SA/PrA), persona, duration_s` (из `durations` рецепта, по умолчанию первая), `ratio`, `variation_axes` ⊂ {hook, persona, awareness, angle, voice, broll}, `reference_ids`, `hook_ids`, `source_static`, `backdrop`, `notes`, `extra_inserts` (существующие локальные картинки) |
| неизвестные поля | отказ, код 3 |

Ось `voice` проходит валидацию, но ничего не меняет: голос выбирается по полу персоны (male Sterling; female Helena с флагом `voice:unverified`).
Без `angle` берётся `spam_calls`, при `axes=angle` направления перебираются. Хук берётся из банка (без `casting` и хуков с `allowed_formats`). Хук, у которого сценарий не проходит линтер досье, пропускается и попадает в `lint_skipped_hooks`. Если не прошёл ни один — отказ.

### 4.2 Строка чата (`order`)
```
python vif.py order "static 6 angle=spam_calls ratios=1:1,9:16; video 2 recipe=faceless_voiced_montage duration=15 axes=hook; budget=40" --dry
```
Сегменты разделяются `;`. Сегмент начинается с `static|video [N]`, дальше идут `key=value` без пробелов. Списки: `ratios, axes, refs, hooks` через запятую.
Псевдонимы: `axes→variation_axes`, `refs→reference_ids`, `duration→duration_s`, `hook→hook_id`, `hooks→hook_ids`. Поля заказа: `budget=`, `batch=`, `title=` (одно слово), `id=`.
`extra_inserts` строкой задать нельзя (нужен список) — для него только JSON. Флага `--budget-credits` у `order` нет.

### 4.3 Что происходит при плане
- `--dry`: всё уходит в `out-vif/dry/<REQ>/` (статика — в `static/` и `static-state/` внутри). Очередь и счётчик не трогаются. 100 outputs планируются за секунды.
- Без `--dry`: статика идёт в `out-vif/static` + `state-vif/static`, видео — в `out-vif/video`. Пишутся `request.json`, `plan.json` и строки в `state-vif/queue.json`.
- Статусы батча в очереди: `planned`, `over_budget`, `cost_unknown` (у этапа нет ценовой подсказки). Батчи `over_budget` и `cost_unknown` `submit` не отправляет: код 6, нужен новый план. После отправки статус `running`, после `wait`, когда все задачи терминальны, — `generated`.
- Если план отклонён, созданные им каталоги удаляются, и тот же `request_id` можно использовать снова. Повтор уже спланированного `request_id` — отказ.
- Оценка = подсказки `cost_hints` из `presets/video/recipes.json` (квоты от 03.10.2026): `nano_banana_pro|2k` 2 · `gpt_image_2_5|1k|high` 1.5 · `elevenlabs_v4|per_char` 0.006 · `wan2_7|720p|per_s` 1.5 · `wan2_7|1080p|per_s` 2.5 · `kling3_0_turbo|720p|per_s` 1.5 · `seedance_2_5|720p|per_s` 7. Это не счёт.
- Этапы видео: `broll` = min(6, max(count, ⌈длительность/5⌉)). Опциональный `backdrop` у chat появляется только при `backdrop` в заказе. Липсинк-сегмент сэндвича с верхней оценкой > 15 с → отказ («split required, never clamp»).

Пример (dry в песочнице): `static 2 …; video 2 recipe=faceless_voiced_montage duration=15 axes=hook; video 1 recipe=text_motion_graphic duration=10; budget=40` → 3 батча, 10 задач, ~17.71 кр. (статика 3.5, монтаж 14.21, text_motion 0).
Типовые отказы: `recipe staged_dialogue_story is blocked: …` и `duration 12 s not offered by faceless_voiced_montage (allowed [10, 15, 20, 30])` — оба с кодом 3.

Код: `vif_plan.py:normalize_request`, `parse_order`, `plan_video_outputs`, `stage_jobs`, `cost_hint`, `plan_static_chunk`, `_plan_request`.

## 5. Рецепты

`python vif.py recipes` (`--json` — полная библиотека) показывает встроенные рецепты (`presets/video/recipes.json`, версия `2026-10-03.2`) и слой исследования (`presets/video/recipes_research.json` — подхватывается автоматически, если файл есть; `--research none` — только встроенные; `--research F` — другой файл).
Импорт исследования: `python vif.py recipes import --file outputs/factory-upgrade-2026-10-03/research/recipes.json [--dest …]`. Принятые записи и issues записываются с `source_sha256`.

| Рецепт | Статус | Шаблон | Длит., с | Платные этапы |
|---|---|---|---|---|
| `ugc_talking_presenter` | implemented_offline_tested | talking_presenter | 10, 15 | character (nano_banana_pro) → voice (elevenlabs_v4) → lipsync (wan2_7, 1 клип) |
| `ugc_presenter_sandwich` | production_tested (VIV_003, 03.10) | sandwich | 20, 25, 30 | character, voice_a/b/c, lipsync_a/c (≤15 с каждый), insert×3 |
| `faceless_voiced_montage` | production_tested (VIV_002, 03.10) | montage | 10, 15, 20, 30 | voice + broll×≥3 |
| `chat_sms_reenactment` | implemented_offline_tested | chat | 10, 15 | backdrop (опционально); пузыри набирает libass; метка Dramatization |
| `text_motion_graphic` | implemented_offline_tested | text_motion | 8, 10, 15 | нет (0 кредитов, без звука) |
| `living_static` | implemented_offline_tested | living_static | 6, 8, 10 | нет; нужен `source_static` (одобренная статика) |
| `staged_dialogue_story` | blocked | — | — | — |

Слой исследования (база → наследует шаблон, этапы и статус): `ugc_talking_head_ui_sandwich`→sandwich, `faceless_voiced_ui_montage`→montage, `living_static_text_story`→living_static, `motion_graphic_ui_card`→text_motion_graphic, `staged_dialogue_two_roles`→staged_dialogue_story (blocked).
Без базы → `blocked`: `greenscreen_presenter_over_broll`, `podcast_tier_list_reply`.
Модификаторы: `hook_stack_variants` реализован как `axes=hook`; `loop_edit_cta_first` не реализован.
Биты исследования переводятся в биты планировщика (`demo` озвучивается как offer, потому что записи UI нет). Варианты на montage, sandwich и talking_presenter получают голосовой CTA «Tap the link below and …».
Исследование не может выставить `production_tested` — такая заявка уходит в issues. Плохая надстройка не портит встроенный рецепт.

Код: `vif_recipes.py:load_recipes`, `merge_research`, `adapt_v1`, `validate_recipe`, `import_research`.

## 6. Исполнение и деньги

### 6.1 Леджер (`state/ledger/ledger.json` + журнал `ledger_log.jsonl`, ОС-блокировка)
```
python vif.py ledger init --cap 100 --note "Max 03.10: cap 100 на ночь"   # один раз; второй init с другим cap → код 6
python vif.py ledger show [--json]                                       # cap · held (reserved+committed+unknown) · released · remaining · actual
python vif.py ledger set-cap --cap 60 [--note …]                          # снизить можно свободно
python vif.py ledger set-cap --cap 150 --allow-raise --note "Max 04.10: поднять до 150"
python vif.py ledger budget add --name C01-ABC --credits 40 --approval "<текст go Max>"   # отдельная строка бюджета
```
- **Резерв делается до вызова сервиса.** Сумма = max(свежая котировка, подсказка плана). Если котировки нет или она ≤ 0 → BudgetError, ничего не зарезервировано.
- Проверки при резерве: held + сумма ≤ cap; held заказа + сумма ≤ `budget_credits` заказа (из очереди); если передан `--budget-name` — held строки + сумма ≤ `credits` строки.
- Переходы: `reserved → committed` (задача создана) | `released` (доказано, что задачи нет) | `unknown` (держится в held). Committed никогда не освобождается. Повтор того же перехода с теми же полями идемпотентен. Другой `job_id` или конфликтующий повтор → отказ.
- Строки бюджета неизменяемы: имя занято — отказ. При первом концепт-submit строка привязывается к одному заказу, для другого заказа она недоступна.
- `actual` (факт списания) хранится отдельно от оценок. CLI-команды для записи факта нет: только `vif_ledger.record_actual` из Python. Обычно факт неизвестен — так и сообщать.
- «Осиротевший» `reserved` этого батча, у которого нет попытки в `jobs.json` и не держится лиз, освобождается в `submit` и `status`.
- Текущее состояние леджера (cap, held, remaining, строки бюджета) — только из `python vif.py ledger show`, не из документов.

### 6.2 Порядок одной отправки (`hf_cli.submit_batch`, по одному этапу, один платный вызов на процесс)
1. Гейт копии и аудита (§7.4); у dry-концепта — отказ (код 3). Батч в очереди `over_budget`/`cost_unknown` → код 6. Нет леджера → код 6.
2. Выбор индексов: `--index/--phase/--outputs` ∩ готовые к отправке (зависимости completed, `attempt_allowed`). Переиспользуемые концепт-этапы (`reuse_of`) не отправляются никогда. `--limit N` — не больше N за прогон.
3. Схема модели: `model get`, кэш в `state/schemas/<model>.json`. Каждый параметр сверяется со схемой (enum). Объекты и массивы (dialogue) передаются файлом `@args/<id>.<param>.json`.
4. Привязка запроса (`send_binding`: батч + outputs + реальные аргументы и хеши файлов) → `generate cost --json` → повторная сверка привязки.
5. Концепт: `bind_budget` — held заказа + прогноз всего **оставшегося** DAG (свежая котировка для готовых, подсказки для остальных) ≤ min(бюджет заказа, строка) и ≤ cap. Иначе волна отклоняется целиком (код 6). Неизвестная котировка или цена любого оставшегося этапа → код 6.
6. Резерв → под блокировкой батча: перепроверка порядка (phase gate), зависимостей, аргументов и привязки → попытка в `jobs.json` (`submitting`, `ledger_key`, `request_fingerprint`) → `generate create <model> … --json` (без `--wait`, таймаут 180 с) → сырой ответ сразу в `raw-cli/<attempt>-<index>.json`.
7. Разбор: ровно один UUID и exit 0 → `committed`. Ошибка до создания (invalid values / missing required / out of credits / not enough credits / unauthorized / session expired / no workspace selected) без UUID → `submission_failed` + release, код 8. Всё остальное (таймаут, 429, мусор, несколько id) → `unknown`, резерв держится, код 7.
8. После первого исхода, отличного от job, прогон останавливается (`break`).

Медиа зависимостей: legacy передаёт **job id** (`--start-image <job>`, `--audio-references <job>`). Концепт передаёт **проверенный локальный файл** из `media/` (CLI сам загружает). Длительность липсинка = ⌈ffprobe скачанного голоса⌉, максимум 15 с; больше → отказ без обрезки. У legacy длительность пересчитывается только если голос уже скачан, иначе остаётся верхняя оценка плана — поэтому `fetch` перед второй волной.
Попыток на индекс — не больше 3 (`jobs.MAX_ATTEMPTS`).

### 6.3 Legacy-батч: команды
```
python vif.py cost   --batch out-vif/video/VIV-…            # котировки готовых этапов, резерв не делается
python vif.py submit --batch out-vif/video/VIV-… [--limit 1] # волна 1: этапы без зависимостей (character, voice, broll/insert)
python vif.py wait   --batch …                                # без выбора ждёт отправленную волну
python vif.py fetch  --batch …                                # media/ + media.json (точная длительность голоса для липсинка)
python vif.py submit --batch …                                # волна 2: lipsync
python vif.py wait --batch … ; python vif.py fetch --batch … ; python vif.py assemble --batch …
python vif.py submit --batch out-vif/static/AIF-… ; wait ; fetch  # статика: fetch = factory.py results + ingest (галерея)
```
`--budget-name` для legacy не передавать: строка проверяется без привязки и отклоняется, если не привязана к этому заказу.

### 6.4 Концепт-батч: порядок A → B → C
Нужны: `plan … --budget-credits N` без `--dry` (бюджет попадает в очередь) и `ledger budget add --name X --credits ≤N --approval "<go Max>"`. Строку можно не передавать в `--budget-name`, только если ровно одна строка уже привязана к этому заказу.
```
python vif.py plan --from-file rows.json --research none --budget-credits 40     # без --dry; напечатает VIV-… батч
python vif.py audit --batch B ; python vif.py cost --batch B ; python vif.py preflight --batch B --outputs VIV_001   # всё бесплатно
python vif.py submit --batch B --budget-name X --phase A          # волна 1: character, voice_a/b/c, insert1..3
python vif.py wait --batch B --phase A ; python vif.py fetch --batch B --phase A
python vif.py submit --batch B --budget-name X --phase A          # волна 2: lipsync_a/c (нужны скачанные голос и персонаж)
python vif.py wait --batch B --phase A ; python vif.py fetch --batch B --phase A
python vif.py assemble --batch B --output VIV_001                 # код 4 ожидаем: human/semantic UNVERIFIED
python vif.py qa --render B/renders/VIV_001 --asr                 # нужно technical/copy/text = PASS, иначе стоп
python vif.py submit --batch B --budget-name X --phase B          # hook-вариант: только voice_a, потом lipsync_a
…wait/fetch/assemble/qa для VIV_002…
python vif.py fetch --batch B --phase C ; python vif.py assemble --batch B --output VIV_003   # brand-only: создавать нечего (submit → 12)
```
- **Phase gate** проверяет для любого этапа output X **все** более ранние outputs в `outputs.json`, а не только base. У каждого должны быть: проверенные скачанные медиа всех канонических этапов; `renders/<id>/<id>.mp4` с SHA, равным `qa.video_sha256`; `qa.timeline_sha256` = digest(timeline); timeline не preflight и `concept_output` совпадает; `qa.sources_sha256` совпадает; states technical/copy/text = PASS. Иначе PhaseError, код 9, ничего не создаётся.
- `--phase` — это `label` строки. У `plan --concept C01 --vary hook --n 2` оба output имеют label `row-1`, поэтому отправлять через `--outputs VIV_001`, потом `--outputs VIV_002`. Submit без выбора при недоделанном A → код 9.
- Исключение: `--override-order --note "<почему>"` (оба флага обязательны, записываются в попытку). Проверки медиа, копии и бюджета этот флаг не снимает.
- `wait --phase A` ждёт все этапы A, включая ещё не отправленные (код 11 до конца). `wait --index <волна>` ждёт только эту волну.
- Пример прогноза (C01, 03.10): A (H002) — 9 новых этапов, 26.26 кр.; B (H004) — voice_a + lipsync_a, 7.75 кр.; C (brand=on) — 0. Итого 34.01 кр. Это подсказки, не котировки.

### 6.5 Коды выхода исполнителя
| Код | Значение | Что делать |
|---:|---|---|
| 0 | ок | — |
| 3 | аргументы, схема, гейт копии, привязка, CLI недоступен, dry-концепт | исправить ввод или перепланировать; денег нет |
| 4 | задача failed, ошибка get/скачивания/декода, таймаут блокировки внутри попытки | `status`, при попытке внутри блокировки — `recover` |
| 6 | нет леджера; cap, бюджет заказа или строки превышен; котировка неизвестна; батч over_budget/cost_unknown | остановиться и сказать Max. У legacy более ранние элементы того же прогона могли уйти — проверить `status` |
| 7 | исход неизвестен | §6.6, **не повторять submit** |
| 8 | отклонено до создания, резерв снят | прочитать ошибку (кредиты, вход, параметры), исправить, отправить снова |
| 9 | порядок фаз, blocked/disputed, батч занят другим процессом | доделать предыдущий output / подождать |
| 10 | частично: часть создана, часть ошибок или недостающих этапов | стоп, `status --json`, разбор |
| 11 | `wait` не дождался / `fetch` нечего забирать | повторить `wait`/`fetch` позже |
| 12 | `submit` ничего не создал (только алиасы или всё уже отправлено) | норма для brand/pacing-варианта |

### 6.6 Неизвестный исход, таймаут, 429, обрыв
| Ситуация | Что в коде | Действие оператора |
|---|---|---|
| `submit` → 7 (unknown, таймаут create 180 с, 429/rate limit на create, непонятный ответ) | 429 **не** входит в список ошибок «до создания» → unknown; резерв держится | 1) `vif.py recover --batch B`: сырой ответ из `raw-cli/` → job (commit) или unknown + кандидаты из `generate list --size 50` (та же модель, тот же prompt или первая реплика, окно −2…+30 мин от попытки). 2) Ровно один кандидат → `recover --adopt`: `generate get`, полный отпечаток запроса, валидный статус и URL → commit. 3) Кандидатов нет → проверить в Higgsfield, что задачи нет → `release --batch B --index N --note "что и когда проверено"` → индекс снова `submission_failed`, резерв освобождён, можно `submit` (≤3 попыток). 4) Несколько кандидатов → не адоптировать, разбирать с Max |
| Процесс умер посреди submit | индекс в `submitting` | `recover`: есть raw → разбор, нет → unknown, дальше как выше |
| 429 / сбой на `generate cost` | котировка None | legacy: код 6 на этом элементе; концепт: вся волна отклонена до резерва. Повторить позже — денег нет |
| 429 / сбой на `generate get` в `wait` | `errors`, код 4 | повторить `wait` позже; задачи идут, повторной отправки нет |
| `wait` дошёл до `--timeout` | не ошибка, код 11 | повторить `wait` |
| Блокировка батча занята до попытки | резерв снят, код 9 | подождать или найти второй процесс |
| Блокировка истекла внутри попытки | код 4, резерв не снят | `status`, `recover` |
| out of credits / unauthorized / session expired | код 8, резерв снят | Max: пополнить или `higgsfield auth login`; затем submit |

`release` откажет, если у индекса есть job, статус терминальный, индекс blocked, свидетельства registry/results говорят о задаче или попыток уже 3.

Код: `vif_exec.py`, `hf_cli.py:submit_batch, parse_create, PRE_CREATION, wait_batch, recover_batch, release_index, fetch_batch, batch_status, phase_gate`, `vif_ledger.py`, `jobs.py:attempt_allowed, register_attempt, release`.

## 7. Мост концепт → видео

### 7.1 Строки эксперимента
CLI: `plan --concept C01 --recipe ugc_presenter_sandwich [--vary <ось>] [--n K] [--change axis=v …] [--budget-credits N] [--dry] [--research none]`. `--recipe` обязателен.
Файл: `plan --from-file rows.json` — непустой массив; CLI-флаги `--recipe/--vary/--change/--n` с ним не сочетаются.
```json
[{"label":"A","concept":"C01","recipe":"ugc_presenter_sandwich","n":1,"change":{"persona":"grandpa_68","voice":"sterling_fixed","brand":"off"},"duration_s":25,"ratio":"9:16"},
 {"label":"B","base":"A","n":1,"change":{"hook":"H004"}},
 {"label":"C","base":"A","n":1,"change":{"brand":"on"}}]
```
- Ключи строки: `concept, recipe, vary, n (1..1000), change, label (уникальный), base (label более ранней строки), duration_s, ratio, budget_credits` (у всех строк и CLI бюджет должен быть один).
- Оси (`vary`/`change`): `hook, persona, emotion, scene, archetype, vibe, recipe, voice, pacing, brand`. Направление, осознанность и формула берутся из концепта и не меняются. `change` — объект или список `axis=value`, null допустим только у `vibe`.
- Ребёнок (`base`) принимает ровно одну ось. Реальная разница снимков должна совпасть с ней (`changed`), побочные поля перечисляются в `derived_changed` и сверяются с графом зависимостей. Отказ получают no-op, дубликат эффективного содержимого, несовместимые hook/pin/cast и будущий base.
- По умолчанию: hook = первый в `hook_ids`; persona = `grandpa_68`, если входит в каст досье, иначе первая подходящая; scene = `hook_scenes[hook]` или `scene`; emotion = `<cid>_arc`; archetype `peer`; vibe нет; brand `off`; voice `sterling_fixed`; pacing `reference`; ratio 9:16; duration 25.
- Кандидаты `--vary`: hook → `hook_ids`; persona → персоны из каста; scene → `scene`+`alt_scenes`; emotion → `<cid>_arc`, `worried_low_intensity` и все эмоции; archetype и vibe → все; brand → off/on; pacing → reference/measured/brisk; recipe → sandwich/faceless_voiced_montage; voice → отказ (вариантов голоса нет). Если подходящих кандидатов меньше N, в stderr печатается «emitted k/N; candidates exhausted» с причинами.
- Концепт-адаптация есть только у `ugc_presenter_sandwich` и `faceless_voiced_montage`. Для смены рецепта нужна длительность, которая есть у обоих (20 или 30; копии C01 ~22 с, поэтому 30). У остальных рецептов — отказ с объяснением.

### 7.2 Какие поля концепта используются (`presets/concepts.json`)
`id, name, status, source, dossier_angle, angle, awareness, formula, hook_ids, hook_scenes, scene, alt_scenes, personas` (теги каста P1–P4), `emotion_arc, formats` (должны пересекаться с возможностями рецепта), `trigger_stack`, авторские `sub/story/chat`.
Персона должна быть из каста. Сцена должна поддерживать направление, иметь человека и не быть «after». Хук должен быть включён, совпадать по направлению и осознанности, полу (`hook_meta.cast`), предмету и пину сцены.

### 7.3 Формулы = порядок битов
| Формула | Биты (+ всегда `proof` перед `cta`) |
|---|---|
| PAS | hook → problem → pain → mechanism → offer → (proof) → cta |
| BAB | hook → before → after → mechanism → offer → (proof) → cta |
| HSO | hook → story → offer → (proof) → cta |
| FAB | hook → feature → advantage → benefit → offer → (proof) → cta |
| contrast | hook → problem → mechanism → offer → (proof) → cta |

- `check_roles` проверяет наличие и порядок ролей и смысловой минимум каждой роли (regex: mechanism — sites/listings/personal details, offer — requests, cta — check/email/result и т.д.). `formula_status: implemented` ставится только при выполнении всех условий.
- Тексты: у C01 — проверенная копия REVIEW-16 (`vif_script.REVIEWED_C01`), у остальных — шаблонные строки + `make_copy`. Авторские `sub/story/chat` допустимы только у HSO, у других формул — отказ («explicit copy revision required»). Строки ради длительности не удаляются: оценка > цель + 2 с → отказ.
- Сегменты: `a` = hook (липсинк A-roll), `b` = все тело (голос на вставках), `c` = proof + cta (липсинк). Для a и c должно выполняться ⌈оценка×1.15⌉+1 ≤ 15 с.
- Метки снимка: `Actor portrayal · AI-generated`, `Dramatization`, `Illustrative B-roll` (+ `Source: …`, если у хука есть атрибуция).

### 7.4 Гейт копии по хешу (до отправки)
- При плане `require_copy` прогоняет каждую поверхность (хук, строки, spoken, сегменты, dialogue этапов, плашки, captions_source, метки) через `lint_item` и `check_guardrails`. Дополнительные правила: «free» только в CTA, а в концепте ещё и только вместе с email; story-слова требуют Dramatization; цифры и превосходные степени требуют `Source:`; у AI-ведущего обязательна метка актёра; dialogue каждого аудио-этапа = текст своего сегмента; script = проекция AST; captions = spoken.
- `copy_sha256` = digest(script, labels, beats, plates, captions_source, label_requirements, dialogue и display-поля этапов) сохраняется в `output.copy_check`. Ещё сохраняются `outputs_sha256` в batch.json, `input_sha256` каждого этапа и `policy_sha256`.
- Гейт срабатывает на `cost`, `submit` (до котировки и ещё раз под блокировкой непосредственно перед create), `audit`, `assemble`, `preflight`. Любое расхождение (правка outputs.json или batch.json, изменение `presets/guardrails.json`, другой отправляемый prompt или файл dialogue) → «re-plan», код 3. Правило: **правили пресеты или копию — перепланировать**.

### 7.5 Повторное использование оплаченных этапов
Ключ содержимого этапа = digest(kind, model, params, prompt, transforms, schema_sha256, identity_reference, ссылки на медиа как input_sha256 источников, входы зависимостей). Имена, пути и время в ключ не входят.
Такой же ключ раньше в **этом же батче** → `reuse_of = <индекс>`, `est_credits = 0`, этап не отправляется; `fetch` копирует запись канонического медиа (с проверкой), `assemble` берёт канонический файл.
Хук-вариант: новые только voice_a и lipsync_a. brand/pacing: 0 новых (`local_only`). Между разными планами переиспользования нет: `state/assets/<input_sha256>.json` пишется при fetch, но ничем не читается.

### 7.6 Аудит (`vif.py audit --batch B`)
Код 0 или 2. JSON `{status, conflicts, warnings, final: "pending_17b", human: "pending"}`.
Проверяет:
- роли формулы и хук: совпадение речи и метаданных, направление;
- каст и пол персоны, факты сцены и адаптацию `split_action_to_broll`;
- согласованность эмоций с битами, отсутствие конкурирующих эмоций в промптах;
- что промпт персонажа содержит личность, сцену и эмоцию;
- липсинк ≤ 15 с с эмоцией;
- вставки: привязаны к битам и локации, mechanism → listings, offer → requests, все биты тела покрыты;
- первое слово ≤ 0.5 с, эталон 2.85 с, оценку относительно цели, границы темпа;
- атрибуцию ребёнка и фиксацию личности (тот же character у hook/brand/pacing).

Предупреждение «estimated duration differs from target >2 s» — не конфликт. Аудит плана не проверяет итоговые пиксели и речь.

### 7.7 Бренд (`vif.py brand`)
Числовая палитра из `presets/brand.json`: ink #16181B, body #363B41, accent #0E93B8, accent_light #16AAD2, surface #FBFCFD/#F4F6F8, danger #C23B3B, success #0E8A5E. CTA — заливка accent, белый текст, радиус 28. Плюс три файла Geist с SHA.
Изменённый или отсутствующий Geist, палитра не по пресету → код 4, и концепт-рендер не начнётся. При `brand=off` шрифт тоже Geist, но стили без бренд-цветов.

Код: `vif_concepts.py:validate_rows, resolve_rows, validate_controls, resolved_snapshot, attribution, candidates`, `vif_script.py:FORMULAS, compile_formula, project, check_roles`, `vif_copycheck.py`, `vif_assets.py:bind_stages, canonical_index, trusted_media`, `vif_audit.py`, `vif_brand.py:snapshot`.

## 8. Монтаж и QA

### 8.1 `assemble` (основной путь)
Что требуется: медиа всех этапов output в `media.json`. У концепта — проверенные (права `own_generated`/`licensed`, SHA, размер, probe, job_id совпадает с журналом). Чего-то нет → «run submit/wait/fetch first». Чужие кадры не подставляются.
Порядок для речевых шаблонов (talking_presenter, montage, sandwich):
1. Таймлайн без субтитров → микс аудио 16 кГц → ASR (`asr_mix.json`).
2. Legacy: `align_script` — написание из сценария там, где речь совпала (включая омофоны бренда: «purse protect» → PersProtect и т.п., а также разбиение через дефис). Где речь отличается, показывается сказанное, и расхождение пишется в `caption_alignment.json`.
3. Концепт: `vif_brand.speech_check` — услышанный текст идёт через тот же гейт копии; критичные токены (отрицания, числа, free/email/removal/request) должны совпасть точно; нормализованная речь должна равняться сценарию. Не PASS → `qa.json` с copy=FAIL и отказ «Post-ASR copy gate». PASS → субтитры из токенов сценария с таймингом ASR.
4. Субтитры по 1–4 слова (≤ 26 символов) → рендер → второй ASR по готовому MP4 (`asr_words.json`) → QA → `bind_qa`.

Концепт-таймлайн (`vif_brand.apply`):
- хук-плашка 0…3 с;
- CTA-плашка по `cta_mode`: у рецептов исследования с голосовым CTA или «no end card» — только голос, иначе `spoken_and_plate`;
- дополнительный экранный текст из плашек — на вставках;
- метки по окнам: `Actor portrayal · AI-generated` весь ролик при A-roll; `Dramatization`, `Source:` весь ролик; `Illustrative example` на каждой вставке (у montage — на всех кадрах);
- каждая вставка привязана к своему биту, длина кадра в пределах темпа (reference 2.85/3.7 с);
- ROI текста считается по метрикам глифов Geist.

Выход: `<id>.mp4` 1080×1920 H.264 High yuv420p 30 fps, CRF 18, +faststart, AAC 48 кГц стерео с loudnorm −16 LUFS, если есть звук; без звука — без аудиодорожки.
Fix2: перед нормализацией `vif_edit.render` измеряет пик полного микса с теми же gain, fade, задержками и
обрезкой. При пике ≤ −70 dBFS (включая декодированную AAC-тишину около −91 dB) loudnorm пропускается,
чтобы не передавать NaN в AAC. Обычный звук сохраняет прежний `I=-16:TP=-1.5:LRA=11`; ошибка измерения
останавливает рендер. Это распространяется на немой B-roll и `ugc-story post-subtitles`.

### 8.2 Ручной монтаж (только legacy)
`timeline --template … --inputs inputs.json --dest D` → правка `D/timeline.json` (тексты, стили ASS, тайминги, fit `cover|blur_fill|blur_full`, motion) → `render --timeline D/timeline.json` → `qa --render D --asr`.
У шаблона `sandwich` в `timeline` нет выбора — он собирается только через `assemble`.
**Концепт-таймлайн руками не править**: `render` проверяет `render_binding`, гейт копии, хеши источников, ROI и видимость меток. Любая правка → «Concept render binding changed; re-assemble», код 3.

### 8.3 QA: проверки и пять статусов
Проверки `qa_video`: codec h264, yuv420p, 1080×1920, 30 fps, длительность ±(0.1 + 1 кадр), AAC 48 кГц и средняя громкость > −35 дБ без клиппинга (или отсутствие аудио), полный декод, число кадров ±2, нет чёрных участков ≥ 0.25 с, видимые склейки между разными источниками (scene detection), контакт-лист реальных кадров. При речи нужен ASR: WER сценарий↔речь ≤ 0.15, ≥ 85 % слов субтитров услышаны в окне титра, субтитры есть и не выходят за длительность. У концепта ещё первое слово ≤ 0.5 с.

| Статус | Legacy | Концепт |
|---|---|---|
| technical | PASS, если все не-текстовые проверки ok | то же + первое слово ≤ 0.5 с |
| copy | всегда UNVERIFIED | `speech_check` финального ASR; FAIL при любой провале ASR/субтитров |
| semantic | UNVERIFIED | FAIL при ошибках `validate_timeline`, иначе из ревью |
| text | UNVERIFIED | OCR (Windows) каждой плашки и титра в 3 кадрах стабильного окна (`ocr_frames/`); исходные стоп-кадры и ключевые кадры должны быть без читаемого текста. Нет ROI или OCR → UNVERIFIED |
| human | UNVERIFIED | только из записи ревью |

`qa.pass`: у legacy — все проверки ok (совместимость), у концепта — все пять PASS. `approved` — все пять PASS, поэтому legacy-рендер никогда не approved. `--review` действует только на концепт.
Без `--asr` при речи провал `asr_available` (у концепта copy = FAIL).
`bind_qa` дописывает `video_sha256`, `timeline_sha256` и у концепта `sources_sha256` — на них опирается phase gate.

Запись ревью (`qa --render D --asr --review human.json`) — только после того, как человек реально посмотрел ролик. Агент не создаёт её от имени Max.
```json
{"reviewer":"Max","reviewed_at":"2026-10-04T12:00:00+03:00","video_sha256":"<sha256 файла mp4>","timeline_sha256":"<vif_assets.digest(timeline.json)>",
 "verdict":"approve","full_video":true,"with_audio":true,"phone_readability":true,"lip_sync":true,
 "identity":true,"performance":true,"scene":true,"broll":true,"honesty":true}
```
Хеши: `python -c "import json,hashlib,sys;sys.path.insert(0,'.');from vif_assets import digest;d='<render dir>';t=json.load(open(d+'/timeline.json',encoding='utf-8'));print(hashlib.sha256(open(d+'/'+t['id']+'.mp4','rb').read()).hexdigest(),digest(t))"`.
`rework`/`reject` → human и semantic = FAIL. Изменился ролик или таймлайн → запись недействительна.
После `qa` с ревью ролик в выдачу не попадёт, пока все пять статусов не PASS.

### 8.4 `preflight` (концепт, офлайн)
Создаёт `batch/preflight/PREVIEW-xxxxxxxx/`:
- `fixtures/` — приватные batch/jobs/media: беззвучные цветные заглушки или исторические фикстуры из `--fixtures manifest.json` (`{"records": {"<stage>": {"fixture_path", "sha256"}}}`);
- рендер каждого выбранного output с вшитой надписью «PREVIEW - LOCAL FIXTURES», синтетическим таймингом слов и OCR плашек;
- `result.json`.

Не вызывает Higgsfield, не трогает леджер, production-медиа, кэш и `renders/`. Все production-статусы UNVERIFIED, `approved=false`.
Код 0 только если text = PASS у всех; без ffmpeg или OCR — 4. `vif.py` отклоняет `qa` и `package` для таймлайна с `preflight: true` (код 4), phase gate такие рендеры тоже не принимает.

### 8.5 `package`
`package --renders d1,d2 --dest D --title "…" [--statics a.png,b.png]` → `D/videos/<id>/` (mp4, timeline.json/.ass, qa.json, contact.jpg, asr_words.json, caption_alignment.json, inputs.json, captions.srt, script.txt), `D/statics/`, `manifest.json` (`approved[]`, `excluded[]` со статусами), `gallery.html`, `<title>.zip`.
Для одобрения нужны пять PASS и актуальный QA. Концепт без одобрения в `videos/` не копируется (только в `excluded`).
Legacy-рендеры сохраняют пакет для просмотра даже без одобрения, с `qa_pass`/`approved` в манифесте.

`package` сверяет SHA256 текущего MP4 с `video_sha256` и `vif_assets.digest(timeline)` с `timeline_sha256`.
Для концепта также перепроверяются канонические исходники через `hf_cli.verify_source` и `sources_sha256`, как в `bind_qa`.
Любой отсутствующий/неверный хеш → `excluded.reason=qa_stale`, `approved=false`; концепт не копируется,
legacy остаётся копией для просмотра с `qa_pass=false`. После изменения нужен новый QA и актуальный просмотр человеком.
`--dest` должен отсутствовать или быть пустым; иначе код 4 `package destination is not empty: <dest>` до любой записи.

```sh
python vif.py package --renders out-vif/<batch>/renders/<id> --dest review-package-new --title "CP review"
```

Код: `vif_assemble.py:build_inputs, assemble, bind_qa, preflight`, `vif_edit.py:build_timeline, render, captions_from_words, align_script, package`, `vif_brand.py:apply, validate, speech_check, checked_alignment, label_windows`, `vif_qa.py:qa_video, rendered_text, validate_review, run_asr`, `vif_asr.py:main`, `textcheck.py:check_frame, compare_frame`.

## 9. Файлы

```
factory/out-vif/
  requests/<REQ>/request.json (только legacy) · plan.json
  dry/<REQ>/plan.json · video/VIV-… · static/AIF-… · static-state/
  static/AIF-…/   batch.json jobs.json raw-cli/ results.json img/ gallery.html items.csv concepts.csv approved.txt   (раскладка статического завода)
  video/VIV-…/    batch.json outputs.json jobs.json raw-cli/<attempt>-<index>.json args/<id>.<param>.json
                  media/<id>.<job8>.<ext> media.json  renders/<VIV_NNN>/…  preflight/PREVIEW-…/
factory/state-vif/
  queue.json  vif_counter.json  schemas/<model>.json  static/registry.json  assets/<input_sha256>.json
  ledger/ledger.json  ledger/ledger_log.jsonl  ledger/reservations/<sha>/ (лизы)  .lock (везде — ОС-блокировки)
```

| Файл | Ключевая схема |
|---|---|
| `queue.json` | `{requests: {REQ: {plan, created, budget_credits}}, batches: [{batch_id, request_id, kind static\|video, dir, est_credits, status planned\|over_budget\|cost_unknown\|running\|generated, updated}]}` |
| `plan.json` | `request_id, created, dry, request` (нормализованный; у концепта `{concept_rows, budget_credits}`), `recipes_version, research {file, sha256}, recipe_issues, outputs[], batches[{batch_id, kind, dir, outputs, jobs, est_credits, cost_unknown, queue_status}], notes, totals`; у концепта ещё `audit` |
| `batch.json` (vif_gen) | `kind, batch_id, request_id, created, dry, recipes_version, research, outputs[], est_credits, items[]`; концепт: `concept_bridge, outputs_sha256, audit, forecast, budget_credits` |
| item | `index, id, output_id, stage, kind image\|audio\|video, model, params, prompt, media {start_image, audio_references…: "@stage"}, depends_on[], ratio, est_credits, cost_source, risk_flags`; концепт: `input_sha256, key, hint_credits, reuse_of, transforms, schema_sha256, segment, beat_ids, visual_subject, identity_reference` |
| `outputs.json` | legacy: `id, recipe, template, angle, awareness, persona, hook, hook_id, script {lines, spoken, cta, est_s, segments?, segment_est_s?}, labels, lint_skipped_hooks, duration_s, ratio, source_static, extra_inserts, jobs, est_credits`; концепт: + `label, kind base\|variation, base_ref, changed, locked, derived_changed, effective_snapshot {schema, concept, controls, resolved, stages, audit}, copy_check {status, copy_sha256, policy_sha256, critical_tokens}, reused_stages, new_stages, local_only` |
| `jobs.json` | `{batch_id, attempt_seq, jobs: {"<index>": {status submitting\|queued\|pending\|in_progress\|completed\|failed\|submission_failed\|unknown, job_id, url (подписанный, только здесь), attempts [{id aN, at, outcome, ledger_key, request_sha256, request_fingerprint(+_sha256), model_schema_sha256, order_override?, adopted_job_id?}], media_sha256?, blocked?}}, conflicts, disputed_jobs}` |
| `media.json` | `{"<index>": {id, output_id, stage, kind, job_id, path, bytes, sha256, probe, fetched_at}}`; концепт: + `input_sha256, rights own_generated, provenance`; алиас: `reused_from` |
| `ledger.json` | `{cap, created, cap_history[{at, cap, from?, note}], entries {key: {request_id, batch_id, index, item_id, model, quote, hint, amount, status, job_id, budget_name, actual?, release_reason?, unknown_note?}}, budgets {name: {credits, approval, created, request_id}}}` |
| `renders/<id>/` | `inputs.json, asr_mix.json, caption_alignment.json, speech_check_mix.json (концепт), timeline.json, timeline.ass, fonts/, render_cmd.json, <id>.mp4, asr_words.json, asr_final.json (qa --asr), qa.json, contact.jpg, ocr_frames/ (концепт)` |
| `timeline.json` | `version 1, id, template, canvas, sources {sid: {path, kind, sha256, provenance}}, video[{src, in, out, fit, motion, role?, segment?, beat_ids?}], audio[{src, in, out, at, gain_db}], captions {source, cues[{start, end, text, roi?}]}, overlays[{text, start, end, style, pos?, roi?}], styles, sections, script, labels, duration`; концепт: + `concept_snapshot, concept_output, brand_render, beats, cta_mode, speech_check, render_binding`; preflight: `preflight: true` |
| `qa.json` | `pass, approved, states {technical, copy, semantic, text, human}, checks[{name, ok, value, expected}], probe, contact_sheet, video_sha256, timeline_sha256, sources_sha256?, speech_check?, text_check?, review?, warnings?` |

## 10. Сценарии «пользователь хочет X»

| Хочет | Делать | Сказать |
|---|---|---|
| «N видео + M статик» | `order "…" --dry` → показать таблицу батчей и кредитов; после «go» тот же `order` без `--dry` → по батчам `cost` → `submit` → `wait` → `fetch` → (видео) повторить для следующей волны → `assemble` | оценка ≠ котировка ≠ факт; что `over_budget`/`cost_unknown` |
| «Ролик как у Guardio, говорящая голова» | `ugc_presenter_sandwich` / `ugc_talking_head_ui_sandwich` (20–30 с, 2 липсинка); короткий 10–15 с — `ugc_talking_presenter` | метка «Actor portrayal · AI-generated» обязательна |
| «Без лица, голос + картинки» | `faceless_voiced_montage` / `faceless_voiced_ui_montage` | UI продукта нет, вставки иллюстративные |
| «Переписка», «только текст», «оживить статику» | `chat_sms_reenactment` (Dramatization), `text_motion_graphic` (0 кр.), `living_static` + `source_static=<png>` (0 кр.) | — |
| «Сценка двух актёров, PiP, подкаст» | рецепт `blocked` | так и сказать, предложить ближайший рабочий рецепт |
| «Вариации хука/персоны концепта C0x» | `plan --concept C0x --recipe … --vary hook --n K --dry` → `cost` (прогноз новых и переиспользованных этапов) → `audit` → `preflight` | цена варианта хука ≈ голос + липсинк хука |
| «Сколько осталось денег» | `ledger show` | held / remaining / факт отдельно |
| «Поменять текст на ролике» | legacy: правка `timeline.json` → `render` → `qa --asr`; концепт: новый план (копия заморожена хешем) | — |
| «Отдай готовое» | `package` (концепт — только approved) | QA-статусы по каждому ролику |

## 11. `SKILL_DRAFT_nx-vif.md` — что актуально

Скилл не установлен. Актуально:
- шаг «сначала `order … --dry`, показать план, траты только по явному согласию»;
- `ledger show`, cap не поднимать без Max;
- код 6 = стоп, unknown → `recover`, без повторной отправки;
- статика через `vif.py fetch`;
- правила копии (только банк хуков; free — только проверка email; метки Dramatization и Actor portrayal; Guardio — только структура).

Устарело или неверно:
- (а) `ugc_talking_head_ui_sandwich` описан как «10–15 с, один липсинк-клип». В коде это вариант sandwich: 20/25/30 с, два липсинка. Один липсинк на 10–15 с — у `ugc_talking_presenter`.
- (б) Монтаж описан через ручной `timeline → render → qa`. Основной путь теперь `assemble` (ASR, субтитры, рендер и QA за один шаг).
- (в) Нет концепт-пути: `plan --concept/--from-file`, `audit`, `brand`, `preflight`, `ledger budget add` + `submit --budget-name`, `--phase/--outputs`, порядок A→B, 5 статусов QA, запись ревью, approved/excluded в `package`.
- (г) Коды 7–12 не описаны.
- (д) Нет требования ffmpeg в PATH и `VIF_HF_CLI`.

## Расхождения со старыми доками (на 04.10.2026)

| Файл | Написано | В коде |
|---|---|---|
| `VIDEO.md` §Рецепты | `production_tested` — «пока ни одного» | `ugc_presenter_sandwich` и `faceless_voiced_montage` — production_tested с `production_evidence`; варианты исследования наследуют (`presets/video/recipes.json`, `vif.py recipes`) |
| `VIDEO.md` §Исполнение | медиа зависимостей передаются job id | так только у legacy; концепт передаёт проверенный локальный файл (`hf_cli.py:build_args`, ветка `concept_bridge`) |
| `VIDEO.md` §Исполнение | коды: 0/3/4/6, «таймаут ожидания — не ошибка» | коды 0/3/4/6/7/8/9/10/11/12; таймаут `wait` → 11 (`vif_exec.py:cmd_wait`); позднее в том же файле есть полная таблица |
| `VIDEO.md` §17a | provenance-кэш `state/assets` используется при переиспользовании | кэш только пишется (`vif_assets.cache_verified`); читателя нет, переиспользование только внутри батча (`bind_stages`, `canonical_index`) |
| `VIDEO.md` §Монтаж, `vif_edit.py` docstring | `timeline` поддерживает шаблоны редактора | CLI `timeline` не даёт выбрать `sandwich` (`vif_edit.py:register` choices), хотя `build_timeline` его поддерживает |
| `VIDEO.md` §Тесты | «VIF: test_vif_recipes, test_vif_plan, test_vif_ledger, test_hf_cli, test_vif_edit» | тестов VIF 13 (`tests/test_vif_*.py` + `test_hf_cli.py`), включая concept_bridge, preflight, render_contract, sandwich |
| `VIDEO.md` (вступление) | команды «из корня nexpanse» (`python factory/vif.py`) | работает из любого каталога (пути от `HERE`); ТЗ доков — запуск из `factory/` |
| `vif.py` docstring | перечислены 18 команд | 21: ещё `brand`, `audit`, `preflight` (`vif.py:build_parser`, `vif_assemble.register`) |
| `VIDEO.md` §BRIEF-19, README | `submit` без выбора при недоделанном A отклоняется | верно, но phase gate требует **все** более ранние outputs, а не только base; у `--vary` в одной строке все outputs имеют один label (`hf_cli.py:phase_gate`) |
| `VIDEO.md` §Монтаж | Arial из C:/Windows/Fonts | только у legacy; концепт всегда Geist из `assets/fonts`, даже при brand=off (`vif_brand.apply`) |
| `SKILL_DRAFT_nx-vif.md` | `ugc_talking_head_ui_sandwich` 10–15 с, один липсинк | 20/25/30 с, два липсинка (`vif_recipes.RESEARCH_BASE` → `ugc_presenter_sandwich`) |
| `VIDEO.md`, README | ledger хранит actual отдельно | хранит, но CLI-команды для записи actual нет (только `vif_ledger.record_actual`) |
# Дополнение 39: адаптеры уроков через Higgsfield

Все внешние видео и чужие image-модели идут через существующий `hf_cli` и леджер. Разработка волны проверена фейками; реальные схемы/цены не угадываются. `vif.py models` перечисляет модели из BRIEF, а executor проверяет параметры через актуальный `model get`. Неподдерживаемый параметр — отказ, без тихого удаления. Нет API-тегов, выдуманных по тексту гайда. Midjourney/Krea/Reve исключены, замены — Recraft/Soul.

```powershell
python vif.py models
python vif.py video-prompt --model seedance_2_0 --file presets/video/lesson_prompt.json
python vif.py model-plan --file presets/video/lesson_request.json
python vif.py cost --batch out-vif/LESSON-ID
python vif.py submit --batch out-vif/LESSON-ID --confirm-credits 12 --note "Max: go до 12 кредитов"
python vif.py image-edit --from AIF_001_v1_9x16 --model 3d_jutsu_angles --instruction "Eye-level three-quarter view"
python vif.py image-edit --from AIF_001_v1_9x16 --model flux_kontext --instruction "Fix only the extra finger"
python vif.py image-edit --from AIF_001_v1_9x16 --model nano_banana_2 --instruction "Preserve shape and exact text" --style-file assets/style.png
```

Число 12 — пример синтаксиса, не котировка/разрешение. План с неизвестной ценой пишет `est_credits:null`, `quote_required`. Известные hints датированы; свежая котировка обязательна. В model-plan можно передать `quote={credits,model,request_sha256,evidence}` для конкретного запроса. Сумма go ограничивает весь request, включая уже удержанное; рост цены требует нового go. До create записываются reserve и journal. Неизвестный исход не повторяется. Локальные media проверяются по SHA до/после quote и перед create. Raw-промпт требует банковскую копию, утверждённый черновик/источник или явно textless-режим. Исполнитель не утверждает новый текст сам.

Построитель видео-промпта использует один camera из locked/dolly/pan/tilt/rack_focus/handheld/one_take, 2–5 ограничений, timeline с финальным hold и одну роль на reference. По умолчанию I2V описывает только движение; multishot включает wide→medium→close→reaction→final. Kling начинает действие немедленно; Seedance получает shooting script и явный звук; Gemini начинает с `<FIRST_FRAME>`, single continuous shot и Do not в теле. Audio — инструкция; API-поддержка проверяется отдельно, неизведанные поля не придумываются.

## Физический хук

`physical_hook` присутствует в recipes, но обычный план не обходит его QC. Используется отдельный конвейер:

```powershell
python vif.py physical-hook start --angle spam_calls
python vif.py physical-hook lock --angle spam_calls --hook H001 --system paper_press --save out-vif/card.json
python vif.py physical-hook keyframe --file out-vif/card.json
python vif.py physical-hook qc --file out-vif/card.json --image out/frame.png --save out-vif/frame-qc.json
python vif.py physical-hook video --file out-vif/card.json --image out/frame.png --qc out-vif/frame-qc.json
python vif.py physical-hook concat --video out-vif/hook.mp4 --ending AIF_001_v1_9x16
python vif.py physical-hook revise --file out-vif/card.json --defect "Contact slides" --keep "Exact headline"
python vif.py physical-hook audit --file out-vif/card.json --qc out-vif/frame-qc.json --request out-vif/LESSON-xxxx/batch.json --video-qc out-vif/video-qc.json --video out-vif/hook.mp4
```

**С 10.10.2026 (BRIEF-46) маршрут переписан по META-PROMPT v2.3.** Причина — прогон 09.10 («льдина»): реестр показывал L4 = 100 %, а
ролик вышел слабым (брусок вместо формы со смыслом, клин лежал сбоку, RED-кадр ушёл в видео, трещина прошла по надписи). Что изменилось и
где границы — без обещаний сверх проверенного:

- **Диалог STEP 1–5 урока заменён выбором.** Урок ведёт живой квиз (5–7 новых направлений, 7–10 новых хуков, 5–7 систем, вопросы человеку).
  Завод не сочиняет: направления берёт из досье (шесть), хуки — из утверждённого банка (до десяти, с `hook_shortfall`), системы — из
  авторского каталога (до семи на направление). Выбор и вопросы человеку — на операторе. Это адаптация урока, а не его буквальное исполнение.
- **Каталог систем — `physical_catalog.py`** (восемь систем: `soap_cut`, `sand_slice`, `clay_slice`, `foam_compress`, `paper_press`,
  `wax_press`, `ice_press`, `elastic_pull`). У каждой — сцена, сборка объекта, материал по пяти признакам MATERIAL-TRUE, инструмент, поза
  до действия с зазором около сантиметра и тенью под кромкой, единственный путь, свет, три **движущиеся** фазы, состояние покоя для финального hold, сила,
  физика, вторичное движение, payoff, звук, строка WATCH FOR и оценка `STRONG / RISKY / WEAK` с причиной. **Форма объекта задаётся направлением**
  (`SHAPES`: телефон для `spam_calls`, папка, бейдж, билет, замок, щит) и несёт зону, куда надпись не ставится; угловые механики
  (`paper_press`, `ice_press`) со щитом не сочетаются. Оценка — подсказка для выбора, генерацию она не запрещает.
- **Карточка `lock`** — все поля STEP 5 и **`duration`** (`--duration N`, целое, не меньше 3 с; у Seedance 2.0 по снятой схеме 4–15).
  Карточка несёт `catalog: 2`. Карточки, сохранённые до волны, оцениваются по прежнему каталогу (их грейд и PROVEN не меняются), но
  компиляторы их не принимают: «lock it again». Перед кадром, QC и видео карточка сверяется с каталогом (`verify_card`) — правка любого
  текстового поля карточки останавливает маршрут.
- **Промпт кадра** — 11 секций полными предложениями из каталога; хук в кавычках один раз, переносы строк словами («line 1 ends after the
  word …», перенос по предложениям и по 16 знаков), один способ нанесения. `recommended_settings` возвращается рядом с планом. Живые кадры
  10.10 (ChatGPT, 0 кр.): форма и поза инструмента совпали с промптом, число строк надписи модель соблюдает не всегда (4–5 вместо 4).
- **QC кадра** — критик отвечает по-английски и **только фактами**: 13 булевых проверок и enum `geometry` (направление и наклон
  вектора, вид (каждому виду дано определение, синонимов нет), состояние и положение инструмента, куда смотрит его рабочая кромка, число и зона контакта, надпись на пути действия,
  целостность, опора, «читается за секунду», «без лишних объектов»). Прозаического описания кадра живой критик не даёт вовсе — поэтому нечему противоречить фактам и нечему
  попасть в промпт. Передачу в видео останавливает любая из 13 проверок и любой факт, расходящийся с механикой каталога; `cosmetic` — только
  то, что критик назвал сверх них (к нему даётся точечный `correction` для человека). Ответ, где проверки и enum противоречат друг другу,
  не оценивается: `QC answer contradicts itself … repeat QC`. Завод не подгоняет механику под отклонившийся кадр — он такой кадр бракует.
  Заметки критика (`keep`, `risk`, `blocking`, `cosmetic`) — текст для человека; что критик ошибся в самих фактах, код проверить не может.
  Живому критику при таком противоречии даётся один повторный взгляд, третьего нет. **Независимо от критика кадр читает Windows OCR**
  (тот же движок, что у статики, но сравнение строже): OCR должен прочитать те же слова в том же порядке, с тем же регистром и ничего
  сверх них — подмена слова, лишняя строка или одна посторонняя буква любого алфавита останавливают передачу (10.10 критик пропустил
  кадр с песком, где OCR прочитал «cans?» вместо «calls?»). Переносы строк, пробелы и знаки пунктуации не сравниваются, прямой и
  типографский апостроф считаются одним знаком; расхождение числа строк с планом — косметика. Если
  движок OCR недоступен, QC отказывает (`OCR engine unavailable`), а не пропускает. Результат лежит в `ocr`.
  Грейд YELLOW без блокирующих дефектов передачу не останавливает — риски уходят в `video_handoff.risks`. `report_ru` — русские подписи,
  сами наблюдения остаются на английском языке критика.
- **Видеопромпт** (`script: physical_v2`): действие, сила и физика — из каталога, уже подтверждённого enum-фактами кадра; фраза о том,
  где стоит инструмент, собирается из этих же фактов и слов каталога. **Ни одно слово критика в промпт не попадает.** Порядок: кадр как
  первый кадр → длительность, 9:16, один план → действие героя → положение инструмента → три движущиеся фазы с таймкодами → один hold 0,6 с
  → сила (зазор плюс рабочий ход) → материал → надпись → четыре авторских якоря (никогда инструмент или деформируемая часть) → камера →
  свет → звук → четыре запрета. `video_handoff` несёт `header` (MODEL, MODE, DURATION, ASPECT, AUDIO, VOICEOVER), `watch_for`, `risks`
  и `ready_to_send`.
- **Модели.** Схема Higgsfield снята только для Seedance 2.0: кадр привязывается полем `start_image`, звук заказывается параметром
  `generate_audio`. В схеме CLI `start_image` имеет тип `object|null`; в argv это один файл, CLI сам собирает объект (котировка 10.10:
  6 с, 9:16, звук — 27 кр.). Ворота запроса читают объединение типов и проверяют кадр как один файл. Для Kling, Gemini и Veo промпт следует адаптации урока, но кадр остаётся `image_references`, длительность и звук не
  подтверждены: `ready_to_send: false`, в `api_schema` сказано, что проверить руками.
- **QC ролика** — английский и enum-проверки `VIDEO_CHECKS`; ложная проверка останавливает ролик, что бы критик ни написал в итоге.
  OCR читает хук на первом и последнем извлечённом кадре; несовпадение останавливает ролик. Кадры берутся по длине видеопотока (у
  Seedance контейнер 6,08 с при 6,0 с картинки), два последних — из финальной полусекунды. В `frames.json` для каждого кадра пишутся
  запрошенная секунда и настоящее время показа кадра, на который она попала (его читает ffprobe); они уходят критику и в `timecodes`.
  Если внутри последних 0,6 с меньше двух **разных измеренных** моментов — или времена прочитать не удалось, — hold не подтверждён и
  ролик не проходит.
- **`physical-hook audit`** — сверка одного прогона с уроком: правила со ссылкой на строку `urok-4/lesson.md` или мета-промпта (число —
  поле `total`), слои `structure` (карточка, промпт кадра и видеозапрос — дословно выход компилятора и называют элементы урока),
  `frame` (кадр осмотрел vision-критик и прочитал OCR) и `clip` (ролик осмотрел критик, длину и звук прочитал ffprobe, хук — OCR). Свидетельства привязаны к прогону
  хешами: промпт — тот, что отправлен (`--prompt-file`), QC — к этой карточке и этому кадру (`--image`), запрос (`--request <батч>/batch.json`)
  — модель, промпт, параметры и файл кадра равны выходу компилятора для этого QC, ролик (`--video`) — файл, который вернуло задание именно этого запроса:
  переданный запрос равен `batch.json` папки целиком, отпечаток отправленной попытки в `jobs.json` совпадает с ним по модели, промпту,
  каждому параметру и медиа, `media.json` несёт тот же индекс, `id`, `job_id` и SHA. `request-preview.json` принимается как запрос, если
  рядом лежит батч с тем же промптом. QC ролика привязан к этому файлу и этой карточке. Правило без привязанного свидетельства не засчитано. Процент —
  доля правил этой шкалы, не оценка креативного качества; хороша ли физика в прозе каталога, шкала не судит — это проверяют тесты и критик.

Углы из досье, 7–10 подходящих банковских хуков, восемь объектных систем (до семи на угол). Один объект, actuator, contact, vector, response, end. RED блокируется; YELLOW концепта требует упрощения или явного risk_evidence. PROVEN требует видео с SHA и неизменный контракт. Изображение — 11 секций, pre-action, один способ текста и protected zone; ChatGPT 0 кр. по умолчанию, опциональный HF-план. Реальный кадр проверяет vision-критик. После PASS строится один промпт: Seedance 2.0, 6 с по умолчанию, 9:16, материал/SFX, без голоса/музыки. Концовка — локальная склейка с одобренным PNG. Готовый MP4 проходит свой `zoom verdict/export`, не наследует approve PNG.

## Аватар

```powershell
python vif.py avatar draft --angle spam_calls --speaker "not sure" --save out-vif/avatar-draft.json
python vif.py avatar approve --file out-vif/avatar-draft.json --speaker 0 --cta 1 --evidence "Max: утверждаю сценарий, спикера 1 и CTA 2" --save out-vif/avatar-approved.json
python vif.py avatar stage --file out-vif/avatar-approved.json --operation angles --image out/actor.png
python vif.py avatar stage --file out-vif/avatar-approved.json --operation lipsync --image out/actor.png --audio out/voice.wav
python vif.py avatar stage --file out-vif/avatar-approved.json --operation voice_change --audio out/voice.wav
python vif.py avatar stage --file out-vif/avatar-approved.json --operation dubbing --video out/actor.mp4
python vif.py avatar pip --file out-vif/avatar-approved.json --avatar out/actor.mp4 --broll out/broll.mp4
```
Каждый `avatar stage` сначала пишет `request-preview.json`; финальный шлюз не отправит запрос без точного согласования Max: покажи превью, после слов Max добавь `reviewed_by: max` и `evidence` и повтори ту же команду с `--request-review <файл>` (как у `image-edit`). Без него `submit` останавливается до create, деньги не резервируются.


Черновик: короткие фразы, филлер, одно самоисправление, три CTA, три профиля при not sure, акустика комнаты, плашки 3–5 слов. До approve use:false; SHA защищает весь сценарий и выбранные индексы спикера/CTA (от нуля). Выбранный CTA включается в точную утверждённую речь. Для внешности — мягкий нейтральный свет, без golden hour. Ракурсы — 3d_jutsu_angles; липсинк — sync_so/wan2_7; voice_change/dubbing — HF с существующим аудио/видео. TTS остаётся в прежнем ElevenLabs-рецепте; платных вызовов здесь автоматически нет. PiP и субтитры собираются локально, требуют просмотра и собственного вердикта.
# Дополнение Fix-1: точные контракты

## Fix-4: человеческое решение между волнами

`phase_gate` проверяет технический QA предыдущего выхода. Он не является человеческим разрешением
на использование лица/голоса. В плане до первой оплаты показан `dependency_review` и команда:

```powershell
python vif.py review-media --batch out-vif/BATCH --index 0,1 --reviewer max --evidence "Max просмотрел эти файлы и разрешил использование лица и голоса"
```

Порядок: submit первой волны → wait → fetch → Max просматривает выбранные файлы → review-media →
submit зависимой волны. Для Safety первая группа — 0,1,2,3,6,7,8, затем 4,5; после A по-прежнему нужен
актуальный QA перед B. Команда записывает reviewer=max, evidence, job_id, SHA и время в media.json.
Она принимает только проверенные own_generated результаты; fetch сам разрешений не выдаёт.
Чужое происхождение lesson/competitor, подмена байтов/задания, пустое evidence и unattended отклоняются.
Это решение об использовании источника, не согласие на деньги и не одобрение готового ролика.

## Fix-4: review специализированного запроса

Первый вызов `image-edit`, `zoom subtle`, `physical-hook video` создаёт план и соседний
`request-preview.json`. В нём видны точный payload, SHA каждого приложения, reference_roles,
request_sha256, visible_text и spoken_text. Max проверяет запрос и приложения. В копии preview
заполняются `reviewed_by: "max"` и `evidence` с его решением; состав фактического текста сверяется
в visible_text/spoken_text. Пустой preview согласованием не является. Повторный вызов исходной команды:

```powershell
python vif.py image-edit --from AIF_001_v1_9x16 --model nano_banana_2 --instruction "Adjust the lighting" --request-review out-vif/edit-review.json
python factory.py zoom subtle --from AIF_001_v1_9x16 --request-review out-vif/subtle-review.json
python vif.py physical-hook video --file out-vif/card.json --image out/frame.png --qc out-vif/frame-qc.json --request-review out-vif/video-review.json
python vif.py revision-set --file out-vif/edits.json
```

В edits.json добавляется объект `request_reviews` с тремя review из соответствующих preview:
`nano_banana_2`, `kling_video_edit`, `voice_change`. Видео/голос должны иметь собственное разрешение
identity по происхождению и SHA; review инструкций его не заменяет. Например, для собственных результатов
этого завода сначала используется review-media в их исходной партии. Передача такого источника в другом
lesson-плане описана через `reference_sources` ниже. Планы не требуют ручной правки batch.json или хешей.
Изменение инструкции, медиа или роли требует нового review; на submit повторяются проверки и обычные
quote/go/ledger ворота. review не создаёт рекламу и не разрешает новый рекламный текст.

Для `revision-set` исходный edits.json содержит, например:

```json
{"reference_sources":{"kling_video_edit":[{"batch":"out-vif/SOURCE","index":4}],"voice_change":[{"batch":"out-vif/SOURCE","index":1}]}}
```

Это дополнение к source_id/source_out/source_state, video/voice и трём инструкциям. Поля video/voice
указывают на fetched файлы из этой партии. Обычный `model-plan` принимает список `reference_sources`
для своего запроса. Проверяются текущие jobs/media и decision по SHA, а не только существование пути.
Отозванное решение или изменённый источник блокируют отправку.

- `python vif.py prompt-test --file request.json` планирует Nano Banana 2 Lite через общие copy/quote/go/ledger ворота.
- `python vif.py revision-set --file edits.json` связывает image-edit, kling_video_edit и voice_change в один набор.
  JSON: source_id, source_out, source_state, video, voice, image_instruction, video_instruction, voice_instruction.
  Каждый план требует своей конкретной котировки и согласия. Подсказка цены — hint/quote_required, priced — только quote для SHA запроса.
- `python vif.py avatar quiz` показывает девять вопросов; `avatar quiz --file answers.json` — оставшиеся.
  `avatar draft --angle spam_calls --brief answers.json` передаёт ответы в генерацию черновика.
  Допущения явно сохранены в brief_assumptions. Сценарий проверяется как HOOK→PAIN→SOLUTION→PROOF→CTA,
  эти же строки идут в speech после approval. CLI create_voice не подтверждён локальной схемой, поэтому L2.13 partial.
- `python vif.py physical-hook video-qc --file card.json --video finished.mp4` извлекает ffmpeg-кадры готового ролика,
  передаёт их критику и сохраняет SHA, дефекты и targeted revise. Критик — advisory.
- `python vif.py physical-hook concat --video part1.mp4 --video part2.mp4 --ending AIF_001_v1_9x16`
  соединяет несколько частей в указанном порядке и одобренную статику. Аудио нормализуется, отсутствующие дорожки получают тишину.
  MP4 требует собственного вердикта. Реальный рендер требует ffmpeg/ffprobe; fake не подтверждает качество файла.

У каждого multi-shot шота своё задание. Единый таймлайн завершает действие до последних 0,6 с и содержит один hold.
Физические системы выбираются по триггеру направления и словам хука, с объяснением. Пять оценок хука — понятность,
релевантность, напряжение, визуализируемость, правдивость. Скрытый контакт, неоднозначный вектор и самосборка дают RED.
Проверка конечного HF prompt извлекает потенциально видимые надписи: допустимый copy не разрешает другой текст в prompt.

## Fix-2: происхождение, правки и физические контракты

Copy-gate проверяет также многострочные кавычки, `Write/Print/Render/Add/Type/Show … on/onto the …`,
`text reads`, `caption`, `label says`. Неполная кавычка, пустая директива или дописанная после кавычек надпись дают отказ.
Это консервативный синтаксический фильтр; проверка реальных пикселей остаётся обязательной.

Identity проверяется по локальному пути и SHA реестра на планировании и перед отправкой. Файлы lesson/competitor,
включая переименованные копии с тем же SHA, запрещены. `Image1`/`Video1`/`Audio1` связываются с файлами `media`;
identity допускается только для зарегистрированного `own:` с разрешением человека. Роль нельзя обойти через action.
Для `zoom subtle` собственное происхождение подтверждается штатным одобренным статическим источником:
reference_approval содержит его ID/out/state/SHA. Перед отправкой повторно проверяются текущий job, пиксели и человеческий approve;
отзыв решения или подмена SHA блокирует запрос. Lesson-происхождение по пути/реестру запрещено и с такой привязкой.

После `vif.py fetch --batch out-vif/BATCH` image-edit автоматически регистрирует проверенный PNG отдельным AIF-источником
через общий аллокатор и обычный ingest. Вывод показывает ID и папку нового статического batch; запись также в `static-sources.json`.
Источник имеет собственный человеческий `factory.py verdict --batch <папка> --state <его state> --id <новый ID> --v approve` и SHA.
Следующий `image-edit --from <новый ID> --source-out <его out> --source-state <его state>` берёт эти пиксели;
после второй правки третья запрещена. Повторный fetch не выделяет новый ID и не переносит одобрение исходника.
Стоимость локальной регистрации — 0, оценка платной генерации хранится отдельно в `generation_est_credits` и исходном HF batch.
OCR/готовность экспорта не наследуются от исходника.

`physical-hook start` возвращает до десяти банковских хуков длиной 5–15 слов; если их меньше семи,
`hook_shortfall` сообщает количество и причину. Слабые оценки видны, такой хук не получает GREEN автоматически.
Каждая система до выбора содержит свою оценку, intact pre-action, способ текста и protected zone под материал.
Геометрия использует ограниченный каталог проверенных контрактов: неизвестная формулировка actuator/vector/response/end
требует пересмотра и даёт RED. Несколько контактов, отсутствие силы, противоположная реакция, чужой объект/материал/метафора
не проходят. Это локальная предварительная проверка, не симуляция физики и не проверка качества сгенерированного видео.
В revise сначала перечисляется сохраняемое, затем исправляемое.

## B-roll-директор 10B

`python vif.py broll plan --file examples/broll53/brief.json` — бесплатный план и промпты независимых вставок.
Полная процедура: [broll.md](broll.md). Кадры — подписка; видео — штатные review/quote/go/ledger.
Студия пока не подключена; H3, Omni/Custom и FLF остаются preview.
