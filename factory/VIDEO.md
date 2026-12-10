# VIF — видео и смешанные заказы контент-завода (03.10.2026)

> **Актуальная документация видео — [docs/video.md](docs/video.md)** (сверена с кодом 04.10.2026). Этот файл — журнал разработки видеослоя;
> при расхождении прав код и `docs/video.md` (например, статусы рецептов и коды выхода здесь устарели).

Добавочный слой поверх статического завода: `factory.py` и его CLI не менялись. VIF пишет только в `factory/out-vif/` и `factory/state-vif/`
(или в `--out/--state`), никогда в `factory/out` и `factory/state`. Все команды — из корня `nexpanse`, Python stdlib; локальная ASR — через `uv`.

```
заказ (JSON или строка чата) ─plan─> out-vif/requests/REQ-…/plan.json + батчи + state-vif/queue.json
  статика:  out-vif/static/AIF-…/batch.json   (обычный планировщик factory.py, префикс VIF, все гардрейлы и линтер досье)
  видео:    out-vif/video/VIV-…/batch.json    (kind vif_gen: одна генерация на этап рецепта, зависимости между этапами)
─submit/wait/recover─> jobs.json (правила jobs.py) + state-vif/ledger (общий бюджет) ─fetch─> media/ (проверено ffprobe + полным декодом)
─timeline─> timeline.json (редактируемый) ─render─> <id>.mp4 1080x1920 H.264 yuv420p 30fps (+AAC 48k при речи) ─qa─> qa.json + contact.jpg ─package─> manifest + gallery + zip
```

## Заказ
JSON (`vif.py plan --request req.json [--dry]`):
```json
{"request_id": "REQ-MAX-001", "title": "…", "budget_credits": 40, "batch_size": 12, "outputs": [
  {"media": "static", "count": 6, "angle": "spam_calls", "awareness": "UA", "ratios": ["1:1", "9:16"]},
  {"media": "video", "count": 2, "recipe": "faceless_voiced_ui_montage", "angle": "spam_calls", "awareness": "PA", "persona": null,
   "duration_s": 20, "ratio": "9:16", "reference_ids": ["guardio:1478237027655533"], "variation_axes": ["hook", "persona"]}]}
```
Строка чата (`vif.py order "…" [--dry]`): `static 6 angle=spam_calls awareness=UA ratios=1:1,9:16; video 2 recipe=faceless_voiced_ui_montage duration=20 axes=hook,persona refs=guardio:1478237027655533; budget=40`.
Поля статики: angle, format, awareness, ratios, persona, style, hook_id, model. Поля видео: recipe, angle, awareness, persona, duration_s, ratio,
reference_ids, variation_axes (hook, persona, awareness, angle, broll; voice пока не варьируется — один голос на пол), hook_ids, source_static, backdrop.
Без angle: spam_calls (или перебор углов при axes=angle). Конечное N любое (≤1000 на строку) — режется на батчи ≤ batch_size; батчи сверх
`budget_credits` получают статус `over_budget` и не отправляются; батч с неизвестной ценой — `cost_unknown` и тоже не отправляется.
`--dry` — только план (out/dry/REQ-…), очередь не трогается; 100 выходов планируются офлайн за секунды.

## Рецепты
`python factory/vif.py recipes` — встроенные (`presets/video/recipes.json`) + исследование (`presets/video/recipes_research.json`, импорт:
`python factory/vif.py recipes import --file outputs/factory-upgrade-2026-10-03/research/recipes.json`). Статус честный:
`production_tested` (финальное видео через этот исполнитель прошло QA — пока ни одного), `implemented_offline_tested`, `blocked` (с причиной).
Исследовательский рецепт с базой (`ugc_talking_head_ui_sandwich` → ugc_talking_presenter и т.п.) наследует этапы и статус базы и добавляет
доказательства (ref_id, тайм-коды, приёмы). Без базы — `blocked`. Модификаторы (`hook_stack_variants` — реализован через axes=hook; `loop_edit_cta_first` — нет).

## Исполнение (Higgsfield CLI, деньги)
```
python factory/vif.py ledger init --cap 100 --note "Max 03.10: cap 100 на ночь"      # один раз; без леджера отправка запрещена
python factory/vif.py ledger show [--json]                                            # cap / held (reserved+committed+unknown) / released / actual
python factory/vif.py cost    --batch <batch dir>          # бесплатные котировки `generate cost` по точным аргументам, ничего не резервирует
python factory/vif.py submit  --batch <batch dir> [--limit 1] [--index 0,1]
python factory/vif.py wait    --batch <batch dir> [--timeout 600] [--interval 5]     # таймаут ожидания — не ошибка
python factory/vif.py status  --batch <batch dir> [--json]
python factory/vif.py recover --batch <batch dir> [--adopt]                          # после обрыва: сырой ответ → job; иначе unknown + кандидаты
python factory/vif.py release --batch <batch dir> --index N --note "что проверено"    # только доказанное отсутствие job
python factory/vif.py fetch   --batch <batch dir>          # видео-этапы: media/ + media.json (sha256, ffprobe); статика: factory.py results+ingest
python factory/vif.py queue
```
Порядок одной отправки (по одному элементу): схема модели (`model get`, кэш `state-vif/schemas/`) → проверка каждого параметра →
котировка `generate cost --json` (нет числа → отказ) → резерв max(котировка, подсказка) в леджере под ОС-блокировкой (cap и бюджет заказа) →
попытка в jobs.json → `generate create … --json` (без --wait) → сырой ответ сразу в `raw-cli/<attempt>-<index>.json` → разбор:
один job id → committed; ошибка валидации до создания → submission_failed + release; иначе unknown (резерв держится, повторной отправки нет).
Этапы видео ждут свои зависимости; медиа зависимостей передаются job id (`--start-image <job>`, `--audio-references <job>`),
массивы/объекты (dialogue) — файлом `@args/<id>.<param>.json`. Длительность липсинка = ceil(длина скачанного голоса), максимум 15 с.
`VIF_HF_CLI` переопределяет путь к CLI (тесты используют `tests/fake_higgsfield.py`), `VIF_HF_CLI=__disabled__` запрещает любые вызовы.
Коды выхода: 0 ок · 3 аргументы/схема · 4 таймаут блокировки или QA fail · 6 бюджет/cap/неизвестная цена (ничего не отправлено).

## Монтаж и QA
```
python factory/vif.py assemble --batch <VIV batch dir> [--output VIV_001,VIV_002]   # скачанные этапы + сценарий → субтитры по ASR → рендер → QA
python factory/vif.py timeline --template talking_presenter|montage|chat|text_motion|living_static --inputs inputs.json --dest <dir>
python factory/vif.py asr      --media <file> --dest words.json        # faster-whisper small из локального кэша, слова с таймингом
python factory/vif.py render   --timeline <dir>/timeline.json          # правьте timeline.json (тексты, стили, тайминги) и рендерьте снова
python factory/vif.py qa       --render <dir> [--asr]                  # без --asr при речи QA падает (ASR не выполнена)
python factory/vif.py package  --renders d1,d2 --dest <dir> --title "…" [--statics a.png,b.png]
```
Субтитры — из реальной речи: ASR микса → выравнивание по сценарию (написание бренда по сценарию только при совпадении/известном омофоне,
иначе показывается то, что сказано, и пишется в `caption_alignment.json`) → 1–4 слова на титр. Типографика — libass по `timeline.ass`
(Arial из C:/Windows/Fonts, копия рядом с рендером), не генерация. QA: h264, yuv420p, 1080x1920, 30 fps, длительность, AAC 48k / отсутствие аудио,
громкость, полный декод, число кадров, чёрные кадры, видимость склеек по реальным кадрам (scene detection), WER сценарий↔речь ≤ 0.15,
совпадение титров с речью в их окне ≥ 85 %, контакт-лист реальных кадров. Визуальную проверку (текст поверх лица, читаемость фона) делает человек/агент по contact.jpg.
Пример полного прогона на существующих ассетах: `outputs/factory-upgrade-2026-10-03/build/rehearsal/run_rehearsal.py`.

## Тесты
`python -m unittest discover -s factory/tests -t .` (TEMP/TMP — в C:/Users/Max/AppData/Local/hermes/cache/scratch). VIF: test_vif_recipes, test_vif_plan,
test_vif_ledger, test_hf_cli (фейковый CLI), test_vif_edit (синтетические lavfi-фикстуры).

## Интеграция 03.10 (ночь): что добавлено и проверено реальными прогонами
- **Новый рецепт `ugc_presenter_sandwich`** (шаблон `sandwich`), база для исследовательского `ugc_talking_head_ui_sandwich`.
  - Структура: A-roll (липсинк: hook + problem) → вставки B-roll под голос (mechanism + offer) → A-roll (липсинк: proof + CTA).
  - Один персонаж (`character`), три голоса (`voice_a/b/c`), два `wan2_7` липсинка (`lipsync_a/c`, длительность = ceil(голос сегмента) ≤ 15 с), `insert` ×3.
  - Сегменты задаются в рецепте: `segments`, `segment_roles`. Валидатор требует, чтобы сегменты покрывали ровно биты рецепта.
- **Биты исследования управляют сценарием.** Биты `research/recipes.json` (hook / problem / mechanism / demo / offer / cta) переводятся в биты планировщика; `demo` озвучивается как оффер, потому что записи UI нет.
  - Тексты берутся из пресетов угла: `sa_sub` → problem, `reveal` → mechanism, `short_promise` → offer.
  - CTA голосом: «Tap the link below and …». Так у Guardio: CTA голосом, без финальной плашки.
- **B-roll по углу:** `broll_scenes_by_angle` (пока `data_brokers`).
- **Темп монтажа.** Длинные реплики режутся на подкадры около 3 с, используются все стоп-кадры. Медиана Guardio — 2.85 с на план.
- **Поле заказа `extra_inserts`**: локальные картинки (например, одобренная статика) как дополнительные вставки.
- **Исправлен баг планировщика:** отказ static-планировщика оставлял пустой каталог заявки, и тот же request_id потом считался «уже спланированным». Теперь каталоги удаляются (тест `test_refused_plan_keeps_request_id_usable`).
- **Ответ `generate create … --json` у CLI 1.1.26**, наблюдался 19 раз: JSON-массив строк-ID `["<uuid>"]`. Парсер его принимает; unknown за ночь — 0.
- **Статус `production_tested`** стоит только у рецептов с `production_evidence` (путь к рендеру и qa.json). Тест проверяет, что QA этого рендера PASS.
- **Ночной прогон:**
  - факт 49.95 кредита (сумма котировок = дельта баланса аккаунта), резерв 56.82 из cap 100;
  - выходы: VIV_003 (sandwich), VIV_002 (faceless), VIV_004–006 (offline), VIF_002 (статика);
  - отчёт: `outputs/factory-upgrade-2026-10-03/READY_REPORT_RU.md`.
- **Ручные приёмы, которые сработали:**
  - `start_image` липсинка можно указать локальным файлом (CLI сам загружает): так передан персонаж с обрезанной фейковой строкой статуса;
  - правка `styles.hook` в `timeline.json` → `vif.py render` → `vif.py qa --asr`.

## BRIEF-17a: concept → video, PLAN

Новый путь разрешает концепт в `persprotect.video-effective/v1`: controls, точную копию и beat AST, источники,
scene adaptation, performance по beats, фиксированный voice, брендовые токены, обязательные labels и timing plan.
Статус карточки `approved/draft` сохраняется как provenance; итоговое видео всегда имеет `final=pending_17b`,
`human=pending`. Исторический PASS рецепта не означает PASS нового concept-варианта.

```powershell
python factory/vif.py plan --concept C01 --recipe ugc_presenter_sandwich --vary hook --n 2 --dry --research none --out $env:TEMP/vif17a-out --state $env:TEMP/vif17a-state
python factory/vif.py plan --from-file plan.json --dry --research none --out $env:TEMP/vif17a-out --state $env:TEMP/vif17a-state
python factory/vif.py cost --batch <batch-dir> --state <temporary-state>
python factory/vif.py audit --batch <batch-dir> --state <temporary-state>
```

`--change axis=value` повторяется для независимого base. `--vary` принимает одну ось:
hook/persona/emotion/scene/archetype/vibe/recipe/voice/pacing/brand. Child допускает ровно одну изменённую ось;
побочные изменения перечисляются в `derived_changed` и проверяются по dependency graph.
`--from-file` принимает непустой массив `{label,base,concept,recipe,n,vary,change,duration_s,ratio}`.
`change` — объект или массив `axis=value`; `base` — label предыдущей строки, её первый реально выпущенный item.
Child клонирует resolved parent, затем применяет изменение. Неизвестные поля, no-op, повторные effective snapshots,
несовместимые hooks/pins/cast, будущий base и несколько осей отклоняются до записи ID/очереди.
N ограничено числом различных совместимых кандидатов; причины исчерпания печатаются явно.

Поддержаны concept adaptations sandwich и voiced montage. Для recipe-only перехода между ними нужен общий
duration=30, ratio=9:16. Другие concept×recipe пары получают объяснённый отказ. Voice variation сейчас
отклоняется: единственный реализованный профиль — `sterling_fixed`; persona-iteration его не меняет.
Эмоции используют face/body/arc_role из `emotions.json`; `worried_low_intensity` снижает интенсивность worried,
сохраняя before-role. `calm` в before-сюжете запрещён. Scene/archetype/vibe/emotion сохраняют identity reference
и передают проверенное изображение родителя как image reference для нового character.

PAS/BAB/HSO/FAB/contrast имеют ordered semantic contracts. Required строки не удаляются ради duration.
Авторские sub/story/chat сохраняются; невозможность честной адаптации вызывает отказ. Для C01 использована
reviewed copy из REVIEW-16: a=hook, b=problem/pain/mechanism/offer, c=proof/CTA. S11 сохраняет место/props/cast,
а телефонный момент переносится во вставку с `adaptation=split_action_to_broll`; проверка фактических кадров
и человеческое решение об адаптации ещё нужны. C04/C11 проходят с duration=30; C03/BAB требует явной copy revision.

`lint_item` и `check_guardrails` проверяют строки, spoken, segments, stage dialogue, plates, captions source и labels.
Free допускается только в CTA; concept CTA явно относится к email. Старые разрешённые CTA сохраняют свою копию.
Source-исключение ограничено provenance-меткой. Проверка выполняется на plan/cost/submit и повторно непосредственно
перед create. Checked-copy hash, stage input keys, actual request/file hashes и schema hash записываются отдельно;
несовпадение требует новой plan revision. Безопасная новая строка тоже не может подменить проверенную копию.

Каждый paid stage имеет content key, `hint_credits` и `reuse_of` (индекс более раннего canonical stage в том же batch).
Имена output, пути и время не определяют содержимое; model, params, prompts, voice, dependency hashes и crop revision
определяют его. Hook-only повторно использует character, body/CTA voice, C lipsync и inserts; новые только voice_a/lipsync_a.
Brand/pacing — local-only, 0 новых генераций. Fetch сохраняет verified media hashes/probes/rights и provenance cache
в временном state/assets; потребитель reuse проверяет файл, SHA, размер, права и source job. Concept lipsync требует
свежий ffprobe проверенного audio, при 15.01+ s — отказ, без clamp; автоматический sentence split пока отсутствует.
Legacy batch без measured metadata сохраняет прежний lifecycle и не получает concept verification;
при наличии измеренной длительности >15 s он тоже отклоняется.

Cost сухого concept batch печатает полный incremental DAG и new/reused stages по каждому варианту, без вызова CLI.
Cost queued batch дополнительно котирует ready wave; полный hint и wave quote подписаны раздельно.
Ledger по-прежнему резервирует max(quote,hint), соблюдает cap/request budget и не пересылает unknown outcome.
Audit даёт exit 2 при конфликтах; отсутствие final OCR/ASR/human checks не выдаётся за итоговый PASS.

Сухой эксперимент для 17b:

```json
[
  {"label":"A","concept":"C01","recipe":"ugc_presenter_sandwich","n":1,"change":{"persona":"grandpa_68","voice":"sterling_fixed","brand":"off"},"duration_s":25,"ratio":"9:16"},
  {"label":"B","base":"A","n":1,"change":{"hook":"H004"}},
  {"label":"C","base":"A","n":1,"change":{"brand":"on"}}
]
```

| Вариант | Новые stages | Dated hints, credits |
|---|---|---:|
| A / H002 | character, voice_a/b/c, lipsync_a/c, insert1/2/3 | 26.26 |
| B / H004 | voice_a, lipsync_a; остальные reused | 7.75 |
| C / brand=on | 0; все paid stages reused, local render запланирован для 17b | 0.00 |
| Всего | 11 новых paid stages | 34.01 |

Это арифметика presets от 03.10.2026, не свежие котировки и не расход. Brand font packaging, ASS/plates,
OCR, post-ASR lint, label visibility и интеграция нового snapshot с renderer/assembler относятся к 17b.
Concept plans пока не следует передавать legacy renderer как готовый проверенный продукт.
# Concept render bridge (BRIEF-17b)

`vif.py brand` prints the numeric preset snapshot and the three packaged Geist
font hashes. Concept renders require these exact font files; missing or changed
Geist fails before ffmpeg. Legacy timelines keep their existing Arial ASS bytes.

`vif.py assemble --batch <concept-batch> [--output <id>]` validates the frozen
copy/stage bindings and verified media provenance, follows canonical reused
stages, and builds the timeline from the effective snapshot. Each measured beat
retains its performance and visual subject; inserts follow the source's beat IDs
and the pacing bounds. Honesty overlays cover their entire required windows:
Actor portrayal · AI-generated, Dramatization, and Illustrative example on inserts.
The frozen caption policy controls CTA plates; research recipes with a spoken
CTA and no end card keep that grammar. Additional planned screen text is typeset
on the inserts, rather than entrusted to generated pixels.

The audio-only first pass goes through the existing copy gate and an exact
critical-token check before captions are created. Captions use script tokens and
ASR timings, including brand homophone merges, hyphen splits and numeric spelling.
Other wording differences refuse assembly, even with a low aggregate WER.
The final MP4 receives a second independent ASR check.

Concept QA records `states.technical`, `copy`, `semantic`, `text`, and `human` as
PASS / FAIL / UNVERIFIED. Missing final ASR, OCR or a full human view cannot produce
an overall PASS. Text QA samples every overlay/caption at the start, middle and
end of its stable ROI window and checks source stills/key frames separately.
`ocr_frames/` retains the actual crops, timestamps and OCR strings in `qa.json`.
Unknown readable source text is not globally whitelisted. A contact sheet alone
does not verify meaning, emotion, lip sync or phone readability.

Supply a human record using `vif.py qa --render <dir> --asr --review <review.json>`.
The record must include `reviewer`, `reviewed_at`, `video_sha256` (file SHA256),
`timeline_sha256` (`vif_assets.digest(timeline)`), and `verdict` approve/rework/reject.
An approval requires true values for `full_video`, `with_audio`,
`phone_readability`, `lip_sync`; semantic review additionally requires `identity`,
`performance`, `scene`, `broll`, `honesty`. Changes to the video or timeline
invalidate the record. The agent does not supply a human approval implicitly.

Packages list only results with all five PASS states in `manifest.approved`;
FAIL / UNVERIFIED appear in `excluded`. Incomplete concept previews remain in
their render directory and are excluded from the exported videos. Legacy review
packages retain their previous layout and technical `qa_pass` compatibility,
but this field alone does not place them in the approved set.

Offline proof must use copies under a temporary directory, with
`VIF_HF_CLI=__disabled__`. Saved VIV_003 is historical P3 footage with different
speech from the 17a C01 experiment: it cannot be relabelled as the exact new A/C
baseline or pass the C01 speech gate. Record this limitation and failed checks
explicitly. If ffmpeg is blocked, report unrun renders/OCR-frame tests instead of
changing those tests or claiming produced MP4s.

## Operator: BRIEF-19 / isolated C01 A ? B ? C

Keep `VIF_HF_CLI=__disabled__` for local plan/audit/preflight/assembly/QA.
The commands below use the fake CLI only. A real paid invocation requires the
operator's actual approval text and deliberate CLI configuration outside this
example. Test approvals and historical fixtures do not authorize payment.

The plan budget is required at concept submission, alongside a named ledger
line. Each line binds to one request, cannot be reused for another request or
rewritten, and leaves other tasks' entries and cap history intact. Holds must fit
both the request budget, the line and the global cap. Before a concept wave's
first create, submit projects held + fresh max(quote,hint) for its ready work +
remaining canonical hints. A price rise beyond 40 refuses the whole wave; quotes
for stages without fetched inputs remain unknown until their later wave. Holds
are estimates, not invoices. Unknown attempts retain their holds.

```powershell
$Work = "factory/local-C01-ABC-2026-10-03"
$State = "$Work/state"
$Out = "$Work/out"
$Name = "C01-ABC-2026-10-03"
$Approval = "<actual operator approval reference/text; fake tests use FAKE ONLY>"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:VIF_HF_CLI = '__disabled__'
python -B factory/vif.py ledger init --state $State --cap 40 --note $Approval
python -B factory/vif.py ledger budget add --state $State --name $Name --credits 40 --approval $Approval
python -B factory/vif.py plan --from-file factory/_review18/rows.json --research none --budget-credits 40 --out $Out --state $State
# Take the batch directory printed by plan; for a fresh isolated namespace:
$Batch = "$Out/video/VIV-20261003-001"
python -B factory/vif.py audit --batch $Batch --state $State
python -B factory/vif.py brand --state $State
python -B factory/vif.py preflight --batch $Batch --outputs VIV_001,VIV_003 --state $State
# Optional historical fixture layout preview (different face/speech/scene):
python -B factory/vif.py preflight --batch $Batch --outputs VIV_001,VIV_003 --fixtures factory/_review18/fixtures/manifest.json --state $State
```

Preflight generates private placeholder media or copies verified historical
fixtures into `batch/preflight/PREVIEW-*/`. It renders the frozen concept's
Geist/brand/plates/labels/caption ROIs, burns `PREVIEW - LOCAL FIXTURES` into the
video and runs raster OCR at stable ROI frames. The JSON records and crops are
local layout evidence. Synthetic timing is never ASR proof: all production QA
states stay UNVERIFIED and approved=false. Preflight never calls HF, reserves
credits, changes production jobs/media, populates the asset cache or writes to
production renders. `qa` and `package` reject these artifacts. Missing ffmpeg,
OCR or a raster FAIL/UNVERIFIED returns 4 and does not count as preflight PASS.

Use `--phase A` (experiment label) or `--outputs VIV_001` on submit/wait/fetch;
`--index` narrows this selection to a ready wave. A concept submit without a
selection would include B and is refused while A is unfinished. Every B create
requires A's complete canonical fetched media and current hash-bound render QA:
technical/copy/text PASS. Human/semantic approval remains a separate final gate.
The exceptional override is `submit ... --override-order --note "<why>"`; both
are required and recorded in the attempt. It never bypasses media/copy/budget
checks. Brand-only C creates nothing and uses A's canonical media for assembly.

Run one ready wave at a time and stop on any unexpected non-zero exit. Assemble
and QA may return 4 solely because human/semantic remain UNVERIFIED: continue
only after opening the MP4 and checking that technical/copy/text are exactly
PASS. Do not continue if any of those three are FAIL or UNVERIFIED.

```powershell
# Fake protocol only; fake results require the test fixture downloader in unittest.
# Ordinary fetch does not turn cdn.example.test URLs into real media.
$env:FAKE_HF_DIR = "$Work/fake"
New-Item -ItemType Directory -Force $env:FAKE_HF_DIR | Out-Null
$env:VIF_HF_CLI = ConvertTo-Json -Compress -InputObject @((Get-Command python).Source, '-B', (Resolve-Path factory/tests/fake_higgsfield.py).Path)
python -B factory/vif.py cost --batch $Batch --state $State
python -B factory/vif.py submit --batch $Batch --state $State --budget-name $Name --phase A --index 0,1,2,3,6,7,8
python -B factory/vif.py wait --batch $Batch --state $State --phase A --index 0,1,2,3,6,7,8
python -B factory/vif.py fetch --batch $Batch --state $State --phase A --index 0,1,2,3,6,7,8
python -B factory/vif.py submit --batch $Batch --state $State --budget-name $Name --phase A --index 4,5
python -B factory/vif.py wait --batch $Batch --state $State --phase A
python -B factory/vif.py fetch --batch $Batch --state $State --phase A
$env:VIF_HF_CLI = '__disabled__'
python -B factory/vif.py assemble --batch $Batch --state $State --output VIV_001
python -B factory/vif.py qa --render "$Batch/renders/VIV_001" --state $State --asr
# Only after A technical/copy/text PASS, restore the deliberately selected CLI.
$env:VIF_HF_CLI = ConvertTo-Json -Compress -InputObject @((Get-Command python).Source, '-B', (Resolve-Path factory/tests/fake_higgsfield.py).Path)
python -B factory/vif.py submit --batch $Batch --state $State --budget-name $Name --phase B --index 10
python -B factory/vif.py wait --batch $Batch --state $State --phase B --index 10
python -B factory/vif.py fetch --batch $Batch --state $State --phase B --index 10
python -B factory/vif.py submit --batch $Batch --state $State --budget-name $Name --phase B --index 13
python -B factory/vif.py wait --batch $Batch --state $State --phase B
python -B factory/vif.py fetch --batch $Batch --state $State --phase B
$env:VIF_HF_CLI = '__disabled__'
python -B factory/vif.py assemble --batch $Batch --state $State --output VIV_002
python -B factory/vif.py qa --render "$Batch/renders/VIV_002" --state $State --asr
python -B factory/vif.py fetch --batch $Batch --state $State --phase C
python -B factory/vif.py assemble --batch $Batch --state $State --output VIV_003
python -B factory/vif.py qa --render "$Batch/renders/VIV_003" --state $State --asr
python -B factory/vif.py status --batch $Batch --state $State --json
python -B factory/vif.py ledger show --state $State --json
# After actual full human viewing and saved hash-bound records:
python -B factory/vif.py qa --render "$Batch/renders/VIV_001" --state $State --asr --review "$Work/human-A.json"
python -B factory/vif.py qa --render "$Batch/renders/VIV_002" --state $State --asr --review "$Work/human-B.json"
python -B factory/vif.py qa --render "$Batch/renders/VIV_003" --state $State --asr --review "$Work/human-C.json"
python -B factory/vif.py package --renders "$Batch/renders/VIV_001,$Batch/renders/VIV_002,$Batch/renders/VIV_003" --dest "$Work/approved" --title "C01 A/B/C"
```

Exit contract for executor commands (success is 0):

| Code | Meaning / operator action |
|---:|---|
| 3 | Invalid arguments/schema/copy/request binding or unavailable HF CLI; correct inputs |
| 4 | Failed job/get/download/decode/render/QA or lock timeout; inspect evidence |
| 6 | Missing/exceeded budget line/request/global cap or unknown quote; no create for refused wave |
| 7 | Unknown service outcome; preserve hold, recover, never resubmit |
| 8 | Rejected before creation; reservation released, inspect validation error |
| 9 | Refused phase order, blocked/disputed job, or busy submit lock |
| 10 | Partial phase/wave: successful work plus errors/missing required work; stop and inspect |
| 11 | Wait not complete or fetch has nothing ready; repeat wait/fetch on the same state |
| 12 | Submit created nothing, including aliases-only C or an already submitted selection |

`wait --index <wave>` waits for that wave only; `wait --phase A` requires all A
stages, including those not submitted yet. Legacy wait without a selection follows
the submitted wave so the next DAG stage can be created after it finishes. A timeout is a non-terminal state,
but exits 11 because the requested wait did not finish. Legacy plans keep their
request structure and generation arguments; the executor's exit codes are now
strict. `recover --adopt` requires the full saved request fingerprint (all params,
normalized prompt and media SHA/source job identity), obtains candidate details
and result URL via `generate get`, and lists insufficient prompt/time-only
matches without adoption. Older attempts without a full fingerprint require
manual investigation. Replaying the same ledger outcome is idempotent; a
conflicting job identity is refused. Submit/status reconcile orphan reservations
under the same batch lock that covers reserve ? attempt/save ? create.

Reproduce the original REVIEW-18 exact script and the new safety regressions,
without paid calls (the original script's B-before-A-render protocol requires an
explicit recorded fixture-only order override):

```powershell
$env:VIF_HF_CLI = '__disabled__'
python -B -m unittest factory.tests.test_vif_preflight_review18 factory.tests.test_vif_preflight_safety -v
python -B -m unittest discover -s factory/tests -t . -v
```

Expected fake creates: A=9, B=2, C=0. With the dated hints/fake quotes, final
committed holds are 34.01 of the named 40-credit line, reserved=unknown=0.
This is protocol evidence, not a service invoice or human/raster approval.
