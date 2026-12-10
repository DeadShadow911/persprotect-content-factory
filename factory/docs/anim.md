# Анимированная статика — `python factory.py anim …`

`anim pack --state` задаёт общий счётчик AIF. По умолчанию это `factory/state`
от каталога завода, независимо от `--out`; стандартный `factory/state-vif/static`
использует тот же счётчик. Для изолированных проб указывайте собственный `--state`:
`python factory.py anim pack --concept C02 --out factory/probe-anim/x --state factory/probe-anim/state`.
Без этого флага отдельный `--out` продолжает общую нумерацию завода.

Локальные 15/20-секундные MP4 по одобренным концептам: Chromium рисует слои HTML-шаблона, ffmpeg двигает фон, накладывает
текстовые спрайты и сводит музыку. **0 кредитов Higgsfield, без сети, без кнопки «Сгенерить».** Ничего не отправляется в Meta,
Drive, Sheets или Telegram. Единственные «необратимые» шаги — человеческие: вердикт `approve`, одобрение музыки, production-экспорт.

Тот же движок делает **статику с точным текстом** (BRIEF-30): `anim still` снимает финальный устоявшийся кадр шаблона в PNG
(без видео и без музыки, 0 кредитов) — текст набран шрифтом Geist из ворот завода, модель картинки его не перерисовывает (§4a).

Сверено с кодом `factory/` на 04.10.2026 (контракт `persprotect.animated-static/v2`, компилятор `anim/2.1`).
Запуск из `factory/`: `python factory.py anim …` (из корня репо — `python -B -X utf8 factory/factory.py anim …`).
Выставлять `PYTHONIOENCODING=utf-8`.

## Команды раздела (полные вызовы, из папки `factory/`)

```sh
python factory.py anim capabilities                                   # оси, шаблоны, layouts, профили, требования к арту
python factory.py anim pack --concept C02 --template A04 --ratio 4:5 --vary art --size 4 --dry --seed 0   # проверить без записи
python factory.py anim pack --concept C02 --template A04 --ratio 4:5 --vary art --size 4                  # записать пак
python factory.py anim pack --concept C02 --mode showcase --ratio 9:16 --size 4                           # 4 разных исполнения
python factory.py anim render --batch out-anim/AIF-20261004-001 --jobs 4
python factory.py anim qa --batch out-anim/AIF-20261004-001
python factory.py anim album --batch out-anim/AIF-20261004-001
python factory.py anim verdict --batch out-anim/AIF-20261004-001 --id AIF_001_v2_4x5 --v approve --reviewer max --reason "решение Max"
python factory.py anim export --batch out-anim/AIF-20261004-001 --prototype     # прототип; production — только с одобренной музыкой
python factory.py anim pack --concept C13 --template A15 --layout-variant laptop --ratio 4:5 --size 3   # досье-карточка (draft C13)
python factory.py anim pack --concept C16 --template A17 --ratio 9:16 --size 1 --seed 0 --timing-profile slow20 --duration-s 20   # доска задач (draft)
python factory.py anim still --batch out-anim/AIF-20261004-001                  # PNG-статики финального кадра + QA, 0 кредитов
python factory.py anim still --batch out-anim/AIF-20261004-001 --only AIF_001_v1_4x5
python factory.py anim verdict --batch out-anim/AIF-20261004-001 --id AIF_001_v1_4x5 --v approve --reviewer max --still
python factory.py anim export --batch out-anim/AIF-20261004-001 --stills         # только одобренные человеком PNG, 4 проверки PASS
python factory.py anim art list
python factory.py anim art inspect --art art_12_hero_P1_woman_55_kitchen_9x16
python factory.py anim art verify --art art_12_hero_P1_woman_55_kitchen_9x16
python factory.py anim art add --file assets/anim_art_incoming/new.png ...      # все поля — в §8
python factory.py anim music list --approved --platform meta
python factory.py anim music inspect --track mixkit_1210
python factory.py anim music audit --batch out-anim/AIF-20261004-001
python factory.py anim music import --file track.mp3 --license-file license.txt ...   # все поля — в §9
python factory.py anim music approve --track <id> --by max --note "<основание>"        # только решение Max
python factory.py anim music block --track mixkit_138
```
Номер пака и id роликов в примерах условные — бери из вывода `anim pack`.

---

## 1. Как устроено

```
concepts.json + angles/hooks (снимок концепта)
   └─ anim pack ── компиляция spec (copy, слои, арт, motion, музыка; хеши всего) ── DOM-preflight в Chromium
         └─ out-anim/AIF-YYYYMMDD-NNN/{pack.json, specs/*.json, concepts.csv}
   └─ anim render ── Chromium растрирует слои → raster/<id>/*.png ── ffmpeg: фон+камера, спрайты, звук → <id>.mp4, sheet.jpg
   └─ anim qa ──── technical · audio · layout · copy · text(OCR) · rights → qa.json
   └─ anim album ─ подписи + MEDIA:<путь> для чата
   └─ anim verdict ─ человек: approve/reject/rework (привязан к SHA-256 MP4) → verdicts.json
   └─ anim export ── export/ (production) или export-prototype/ (по явной просьбе)
   └─ anim still ── (без render/ffmpeg) финальный кадр DOM → stills/<id>.png ── QA technical · layout · copy · text → stills/qa.json
         └─ anim verdict --still (SHA-256 PNG) → stills/verdicts.json └─ anim export --stills → export-stills/ + manifest.json
```

**Spec** — JSON-контракт одного ролика. Он хеш-привязан к: снимку концепта и авторским ролям направления, тексту хука из банка,
шаблону (`template.json` + `template.html` + общие `template.js`/`template.css`), `profiles.json`, `placements.json`,
`readability.json`, `art_selection.json`, бренду (палитра/шрифты из `vif_brand`), записи арта и SHA-256 трека/лицензии.
Изменение **связанных** источников выбранного spec (полей снимка концепта и ролей направления, текста хука, файлов шаблона и профилей, записи
арта, файла/лицензии выбранного трека) делает пак невалидным; правка несвязанной записи (другого концепта или трека) — нет. Отказ при этом: `load_pack`/`render`/`qa`/`export` откажут (`source_tamper`, `template_tamper`, `profile_tamper`, `spec_tamper`…).
Тихой миграции нет — нужен новый `anim pack`. Паки старого контракта v1 (например `out-anim/AIF-20261003-001`) открываются
с отказом `schema: object unknown/missing keys` (код 3).

**Слои и движение.** Фон/арт (группа `world`) и текст на носителе A04/A06 (группа `surface:<art_id>`) двигает камера
(ffmpeg `zoompan`, суперсэмплинг 1.5). Остальной текст (`overlay`, `labels`) закреплён и не двигается камерой;
у блоков бывает собственная анимация (подсветка/появление). Хук и honesty-лейблы видны с первого кадра, каждая видимая роль
должна «устояться» минимум на 4 с до конца ролика.

**Выход:** H.264 yuv420p, CRF 20, 30 fps, AAC 48 kHz stereo 128 kbit/s, `+faststart`; 1080×1920 (9:16), 1080×1350 (4:5),
1080×1080 (1:1); 15 или 20 с. Звук: обрезка трека с `suggested_offset_s`, fade-in 0.4 с, fade-out 1.2 с, двухпроходный
`loudnorm` к −18 LUFS, true peak −1.5 dBTP.

### Внешние зависимости

| Что | Откуда берётся | Если нет |
|---|---|---|
| Playwright | `nexpanse/competitors/.venv/Lib/site-packages` подкладывается в `sys.path` на время запуска (иначе — системный) | `ImportError` → отказ `preflight_unavailable` (код **5**) уже на `anim pack`; в `anim render` `ImportError` не перехватывается — трейсбек (код 1) |
| Chromium | `competitors.browser.launch_chromium`: сначала встроенный Chromium Playwright (`%LOCALAPPDATA%\ms-playwright`), при «Executable doesn't exist» — установленный Google Chrome (`channel="chrome"`). На этой машине работает второй путь | preflight недоступен → код 5. В preflight ловятся только `ImportError`/`OSError`; другая ошибка Playwright может выйти трейсбеком (код 1) |
| Профиль/temp браузера | `out-anim/<batch>/scratch/` (render), системный temp `preflight27-*` (удаляется; переопределяется `FACTORY_SCRATCH`), `qa-frames/<id>/scratch` (маски QA). Сеть заблокирована роутингом: пропускаются только `file:`, `data:`, `about:` | — |
| ffmpeg + ffprobe | `PATH`; если их нет, `ensure_ffmpeg()` добавляет новейший `%LOCALAPPDATA%\hermes\tools\ffmpeg-*\bin` (сейчас `ffmpeg-9.0.1-win32-x64`). Вызывается в начале любой `anim`-команды | render: «anim unavailable/invalid input» (код 4); qa: technical/audio → UNVERIFIED/FAIL; `music import/inspect` — код 4 |
| Windows OCR | `ocr_windows.ps1` → `Windows.Media.Ocr`, язык en-US (PowerShell) | text-проверки → UNVERIFIED; `art verify` → код 5; `art add` → `art_ocr_unavailable` (код 5) |
| Шрифт Geist | `assets/fonts/Geist-{Regular,SemiBold,Bold}.ttf` через `template.css` | layout QA: `font substitution` → FAIL |

Время (ориентир прежних прогонов, не замер этой сессии): `anim pack --dry` ≈ 6 с на пак; render ≈ 5–20 с на ролик;
QA с OCR ≈ 30–90 с на ролик, QA последовательный.

Код: `anim_render.py:ChromiumStates.__enter__`, `preflight`, `tool_versions`, `build_ffmpeg_args`, `build_mux_args`, `audio_filter`, `camera_filter`;
`anim.py:ensure_ffmpeg`; `competitors/browser.py:launch_chromium`; `textcheck.py:ocr`, `ocr_structured`.

---

## 2. Типовой сценарий (что делает агент)

| Пользователь хочет | Команда | Примечание |
|---|---|---|
| Посмотреть, что доступно | `anim capabilities` | оси, шаблоны, layouts, layout_ratios, требования к арту, правила читаемости, профили |
| Проверить, соберётся ли пак (пак не сохраняется) | `anim pack … --dry --seed 0` | печатает полные specs JSON, ID не присваивает; Chromium-preflight использует системный temp, удаляет его сам |
| Собрать пак | `anim pack --concept C02 --template A05 --ratio 9:16 --size 4 --vary motion` | печатает абсолютный путь батча |
| Отрендерить | `anim render --batch <путь>` | resume по кэшу; повтор безопасен |
| Проверить | `anim qa --batch <путь>` | с прототипной музыкой код всегда **4** (rights FAIL) — смотреть статусы по проверкам |
| Показать в чат | `anim album --batch <путь>` | первые 4 ролика + `sheet.jpg` |
| Записать решение Max | `anim verdict --batch <путь> --id AIF_006_v2_9x16 --v approve --reviewer max --reason "…"` | только по явному решению человека |
| Отдать файлы | `anim export --batch <путь>` / `--prototype` | production сейчас невозможен (нет одобренной музыки) |
| Статика с точным текстом без кредитов | `anim pack … ` → `anim still --batch <путь>` → `anim album` → `anim verdict … --still` → `anim export … --stills` | музыка не нужна; экспорт — только с вопросом к Max (§4a) |

Всё, кроме решений человека, агент может запускать сам: кредиты не тратятся. `export --prototype` — только по явной
просьбе пользователя. `verdict` и `music approve` — только по прямому решению Max в этом разговоре.

---

## 3. `anim pack` — план и запись пака

```
python factory.py anim pack --concept C02 [--template A03|A01|A02|A13|A04|A06|A05|A10|A14|A15|A16|A17|auto|L0] [--ratio 9:16|4:5|1:1]
    [--mode test|showcase] [--vary <ось>] [--size N] [--matrix] [--dry]
    [--layout-variant <id>] [--art <art_id>] [--style-profile light|ink-dark|accent|photo-dark]
    [--timing-profile overview|hook_intro|slow20|paced15] [--duration-s 15|20]
    [--motion breathe|push|drift|none|pop|slide] [--track <track_id>] [--seed N] [--source <static_id>] [--out <dir>]
```

| Флаг | По умолчанию | Смысл и ограничения |
|---|---|---|
| `--concept` | обязателен | ID из `presets/concepts.json`. Статус концепта **не проверяется**: draft (C03…) тоже соберётся, если проходит гейты; в spec это видно только по `effective_capabilities.content_ready` (true лишь для C01/C02). Предупреждать пользователя, что draft — не одобренный текст. Хук базы — первый в `hook_ids` концепта |
| `--template` | `A03` | см. §5. `auto` — детерминированная ротация совместимых шаблонов по `seed` (только A01–A14: A15/A16/A17 в `auto` и в `--vary template` не входят); `L0` требует `--source` |
| `--ratio` | `9:16` | 1:1 использует центральный кроп арта 4:5 |
| `--mode` | `test` | `test` — одна ось относительно базы; `showcase` — фиксированный набор исполнений (ниже). При `--matrix` режим игнорируется |
| `--vary` | `motion` | одна ось из: `music, motion, font_profile, color_profile, template, hook, art, layout_variant, style_profile, timing_profile, duration_s`. В `test` несколько осей через запятую → отказ `test_one_axis` (код 3) |
| `--size` | `4` | `test`/`showcase`: 1–4 (база + до 3 вариантов); при `--matrix` — 3–4 (на матрицу не влияет). Иначе `pack_size` (код 3) |
| `--dry` | — | всё проверить и напечатать `{"credits":0,"specs":[…]}`, пак не сохраняется; preflight по умолчанию пишет только в системный temp, без записи под `factory/`. `FACTORY_SCRATCH` задаёт существующий доступный каталог для scratch; выбирайте его вне `factory/` |
| `--matrix` | — | discovery ≤200 ячеек: шаблоны {root, A03, A02, A13 — те, что знают формулу} × все хуки концепта × движения (breathe/push/drift/none, если у шаблона есть совместимый арт, иначе none/pop/slide) × все треки реестра. Остальные флаги стиля/арта/тайминга не применяются (дефолты). Любой отказ ячейки обрывает весь план. `L0` и >200 ячеек → `matrix_limit_or_legacy`. Пак помечается `pack_mode=comparisons`, `interaction=true` |
| `--layout-variant` | `default_layout` шаблона | см. §5; неизвестный → `incompatible_layout`; не поддержанный в ratio → `capacity` (код 3) |
| `--art` | авто | ID из реестра арта. Без загрузки файлов и без подмены: несовместимый → `incompatible_art`, неизвестный → `unknown_art` |
| `--style-profile` | `light` | `photo-dark` без арта → `missing_art` |
| `--timing-profile` | `overview` | `slow20` только с `--duration-s 20` (`incompatible_timing`) |
| `--duration-s` | `15` | 15 или 20 |
| `--motion` | `breathe` | камера базы (§7) |
| `--track` | `mixkit_1210` | ID трека из `assets/music/registry.json`; неизвестный → `unknown_track` |
| `--seed` | номер следующего батча в `--out` | влияет только на выбор при `--template auto`; пишется в `variation.seed` |
| `--source` | — | только для `L0`: ID одобренной статики (§5.10) |
| `--out` | `factory/out-anim` | **должен лежать внутри `factory/`**, иначе `write_scope` (код 3). Исключение: `--dry --seed N` вообще не проверяет `--out` |

Флагов `--font-profile`/`--color-profile` нет: база всегда `standard`/`brand_light`, менять их можно только осью `--vary`.
Флага `--allow-risky` у `anim` нет.

### Режим `test` (по умолчанию)

База + варианты, в каждом меняется ровно одна ось; copy, арт и музыка заморожены, если ось не про них. Перебираются
альтернативы оси по порядку; вариант, отказавший по `missing_art, missing_hero, missing_art_roi, incompatible_art,
incompatible_cell, incompatible_layout, capacity, no_visual_change, test_role_visibility`, молча пропускается — пак
получается **честно меньше** `--size` (без дублей). Любой другой отказ (например `overflow` от DOM, `missing_surface`, `copy`)
обрывает весь пак. Варианты `layout_variant` обязаны сохранить тот же набор видимых ролей (`test_role_visibility`).

Альтернативы по осям (в таком порядке):

| Ось | Значения-кандидаты |
|---|---|
| `motion` | push, drift, none, pop, slide, breathe (кроме текущего). У базы без пикселей арта (solid canvas) камера ничего не меняет → только pop, slide |
| `music` | все треки реестра, кроме текущего; дубли по декодированному PCM отказываются (нужен ffmpeg) |
| `font_profile` | bold, compact |
| `color_profile` | brand_dark, accent_soft |
| `style_profile` | остальные из light/ink-dark/accent/photo-dark (photo-dark — только при арте); невидимая разница → `no_visual_change` |
| `timing_profile` | остальные (slow20 — только при 20 с) |
| `duration_s` | 15↔20 |
| `layout_variant` | остальные layouts шаблона |
| `template` | другие шаблоны, знающие формулу концепта; при наличии арта — только те, где этот арт совместим. Copy пересобирается из тех же авторских ролей, видимые роли могут отличаться (`derived_changed: role_visibility`) |
| `art` | совместимые записи реестра (порядок §8) |
| `hook` | другие `hook_ids` концепта; тело (sub) заморожено от базы |

Примеры: `--template A05 --vary motion --size 4` → база + pop + slide (3 ролика: A05 без арта).
`--template A04 --vary art --size 4` (9:16) → poster + phone + notebook + sticky.

### Режим `showcase`

`--mode showcase --ratio 9:16 --size 4` → «C02 · показ 4 исполнений»: A05 `numbered_stack`, A10 `two_plus_one`,
A14 `paper_editorial`, A04 `poster` (первые `--size` из этого списка). Один концепт, тот же хук и трек; шаблон, layout,
арт и видимость ролей меняются совместно → `interaction=true`, `pack_mode=showcase`. Это сравнение исполнений, не
доказательство причины. Запрещены с showcase: `--matrix`, `--source`, `--art`, `--timing-profile slow20` (`showcase_controls`).
`--template`, `--vary`, `--layout-variant` игнорируются. **1:1 отказывает** (`capacity`: A10 two_plus_one не поддерживает 1:1).

### Что `pack` пишет

`out-anim/AIF-YYYYMMDD-NNN/`:
- `pack.json` — `version:1`, `batch_id`, `created`, `credits:0`, `specs`, `pack_mode`, `interaction`, `spec_hashes`, `verdicts:{}`, `capacity_preflight` (DOM-замеры);
- `specs/<id>.json` — по файлу на ролик;
- `concepts.csv` — `id, concept, template, ratio, parent, changed, interaction, spec_sha256`.

ID роликов: `AIF_<NNN>_v<k>_<9x16|4x5|1x1>`, `v1` — база, у остальных `parent_id` = база. `NNN` — номер батча за день,
поэтому ID уникальны только внутри батча. Печатается абсолютный путь батча.

Перед записью пак несколько раз проходит **DOM capacity preflight** (тот же `measure()`, что и при рендере, с реальным
Geist): база, каждый вариант (в test), весь набор и ещё раз при записи. Отказ вместимости не создаёт пак. Preflight — это проверка вместимости,
не encoded QA и не готовность к production.

Код: `anim.py:plan`, `variant`, `attribution`, `resolve`, `save_pack`, `cmd_anim`, `register`; `anim_compile.py:compile_spec`, `_validate_spec`; `anim_render.py:preflight`.

---

## 4. Остальные команды

### `anim render --batch <dir> [--only <id> …] [--jobs 1..8]`
Читает `pack.json`/`specs` (с проверкой хешей), растрирует слои в Chromium, кодирует ffmpeg. Пишет:
`raster/<id>/` (`base.png`, `all.png`, спрайты слоёв, `*_idle.png`/`*_past.png` для подсветки, `layout.json`, `raster.json`),
`cache/<videokey>.mp4` (немое видео), `<id>.mp4`, `<id>.jpg` (последний кадр), `<id>.row{0,1,2}.jpg`,
`sheet.jpg` (до 4 колонок × строки 0 с / 3 с / финал, из декодированного MP4) + `sheet.json`, `render.json` (кэш).
Печатает JSON `{"<id>": "rendered"|"cached"}`.
- Кэш трёхуровневый (raster / video / mux): повтор команды досчитывает только недостающее, браузер не запускается, если
  растры целы. Варианты, отличающиеся только музыкой, делят одно кодирование видео.
- `--only`: подмножество ID; если выбран вариант по `style_profile`/`color_profile`/`layout_variant` без базы, база
  растрируется для сравнения, но не кодируется. `--jobs` параллелит кодирование/mux; растеризация последовательна.
- Отказы: `layout` (layout QA FAIL, код 4), `no_visual_change` (стиль/цвет/layout дали тот же all-visible PNG, код 4),
  `capacity`/`overflow`/`hero_geometry` (код 4), `jobs`, `unknown_only_id` (код 3), нет ffmpeg/ffprobe (код 4).
  Батч блокируется `.lock`; занят дольше 10 с → код 4 «state is locked by another factory process».
- Не запускать render и qa одного батча параллельно.

### `anim qa --batch <dir>`
Шесть проверок на каждый MP4 (§10). Пишет `qa.json`, `qa-frames/<id>/…` (кропы, full-frame, маски, `mobile360/`), и
перезаписывает `specs/*.json` и `pack.json` (поле `spec.qa`, новые `spec_hashes`). Печатает JSON результатов.
Код выхода: **4** — хоть одна проверка FAIL, **5** — нет FAIL, но есть UNVERIFIED, **0** — всё PASS.
⚠ Пока музыка прототипная, `rights` = FAIL у всех → `anim qa` всегда возвращает 4. Пользователю сообщать по проверкам:
«technical/audio/layout/copy PASS, text …, права — прототип».

### `anim album --batch <dir>`
Только чтение. Первая строка: `C02 · тест <ось> · база + N` | `C02 · показ N исполнений · interaction=true` |
`независимые сравнения с базой`. Далее по первым 4 роликам: подпись (ID, что изменено/название исполнения, layout,
`QA <статус>; права <статус>`, видимые и опущенные роли, derived-изменения, «0 image credits · approve/rework — решение
человека») и строка `MEDIA:<абсолютный путь .mp4>`; в конце `MEDIA:<…>/sheet.jpg`.
Нет рендера → `missing_render` (4); нет `sheet.jpg` → `missing_sheet` (4). Флага `--json` нет. Ролики после 4-го не показываются.
Если есть статики (`anim still`), после ролика печатается строка статики (`<id> · статика PNG 1080×1350 · A16/flat · QA <статус>
(technical/layout/copy/text) · видны: … · музыка не нужна · 0 кредитов · approve/rework — решение человека (verdict --still)`) и
`MEDIA:<…>/stills/<id>.png`. Пак только со статиками (MP4 нет): музыка не проверяется, `sheet.jpg` не нужен, нет PNG → `missing_still` (4).

### `anim verdict --batch <dir> --id <id> --v approve|reject|rework [--reviewer max] [--reason "…"] [--still]`
Пишет в `verdicts.json`: `{v, reviewer, reason, at, media_sha256}` — хеш **текущего** MP4 (нет MP4 → код 4).
С `--still` — вердикт статике: `stills/verdicts.json`, хеш **текущего** `stills/<id>.png` (нет PNG → `missing_still`, код 4).
Reviewer с `claude|codex|agent|assistant` в имени → `human_verdict_required` (4). `--reviewer` по умолчанию `max`, поэтому
агент запускает команду **только** передавая решение Max/CP дословно. Перерендер меняет хеш → прежний approve для экспорта
недействителен.

### `anim export --batch <dir> [--prototype] [--stills]`
Экспорт всего пака целиком (all-or-nothing): если хоть один ролик не проходит гейт, не копируется ничего.
`--stills` — экспорт статик (§4a), а не роликов; вместе с `--prototype` → `incompatible_export` (код 3).

| | production (`export/`) | prototype (`export-prototype/`) |
|---|---|---|
| Музыка | статус `approved`, `paid_ads_allowed`, `meta` в platforms, `approved_by/at/note`, `license_evidence=full_local_text`, не истёк — иначе `music_rights` (**код 6**) | только целостность файла и лицензии |
| Рендер | `<id>.mp4` есть, иначе `missing_render` (4) | то же |
| QA свежий | `spec_sha256` и `media_sha256` в qa.json совпадают, иначе `qa_stale` (4) | то же |
| QA статус | technical, audio, layout, copy, text, rights — все PASS | те же без rights; FAIL блокирует, UNVERIFIED допускается и сохраняется в manifest |
| Человек | `approve` с тем же `media_sha256`, reviewer не агент — иначе `human_verdict_required` (4) | не требуется |
| Имена | `<id>.mp4` | `PROTOTYPE_<id>.mp4` |

Пишет файлы и `manifest.json` (batch_id, prototype, items: spec/media хеши, canvas, template, layout, профили,
capabilities, видимые роли, music-запись, qa, human). Печатает путь папки. Наружу ничего не отправляется.
**Сейчас production-экспорт невозможен:** в реестре нет ни одного одобренного трека.

### `anim capabilities`
JSON: `axes`, `templates`, `art_actions`, `pack_modes`, `art_kinds`, `art_requirements`, `surface_geometry`,
`readability`, `profiles`, `layouts`, `duration_s`, `layout_ratios`, `art_cost_credits: 0`. Корневой
`python factory.py capabilities --json` показывает дерево `anim` в `command_actions` и `manual_complete`.

### Коды выхода (все `anim`-команды)

| Код | Когда |
|---|---|
| 0 | успех |
| 2 | copy-гейт: `copy` (lint/guardrails), `free_scope`, `free_text` — пересказать правило, текст не переписывать |
| 3 | отказ контракта/аргументов (`Refusal` по умолчанию): несовместимость, неизвестные ID, `capacity` по `layout_ratios`, тамперинг, `write_scope` |
| 4 | FAIL/невыполнимо: DOM `overflow`/`capacity`/`hero_geometry` на preflight, отказ render, `missing_render`, `qa_stale`, `qa_export_gate`, `human_verdict_required`, `art_contains_text`, ошибки ОС/ffmpeg/блокировки («anim unavailable/invalid input») |
| 5 | UNVERIFIED (`qa`, `art verify`), `preflight_unavailable` (нет Playwright/браузера), `art_ocr_unavailable` |
| 6 | права на музыку: `music_rights`, `human_music_approval`, `music audit` с не-PASS |

Текст отказа печатается в stderr как `<reason>: <detail>`.

Код: `anim.py:cmd_anim`, `export_pack`, `load_pack`, `album_caption`, `cmd_music`; `anim_render.py:render_batch`, `valid_cache`; `anim_qa.py:qa_batch`; `anim_compile.py:Refusal`.

---

## 4a. Статика с точным текстом: `anim still` (BRIEF-30)

Зачем: генератор картинок каждый раз перерисовывает рекламный текст (OCR-дефекты, слабая иерархия). Шаблоны anim набирают
текст из ворот завода шрифтом Geist поверх зарегистрированного арта — финальный кадр такого шаблона и есть статика
с точным текстом. **0 кредитов, без сети, без музыки, без ffmpeg-рендера.** Подходит любой пак: A01–A17 и L0.

```sh
python factory.py anim pack --concept C15 --template A16 --layout-variant notebook --ratio 9:16 --size 3   # обычный пак
python factory.py anim still --batch out-anim/AIF-20261004-002            # все споты пака; --only <id> … — часть
python factory.py anim album --batch out-anim/AIF-20261004-002            # подписи + MEDIA:<…>/stills/<id>.png
python factory.py anim verdict --batch out-anim/AIF-20261004-002 --id AIF_002_v1_9x16 --v approve --reviewer max --still
python factory.py anim export --batch out-anim/AIF-20261004-002 --stills  # → export-stills/ + manifest.json
```

### `anim still --batch <dir> [--only <id> …]`
- Для каждого spec открывает тот же DOM-конвейер, что render/preflight (шрифты, авто-подбор хука, отказы `capacity`/`overflow`/
  `hero_geometry`), ставит **финальный устоявшийся кадр** (`t = длительность − 1/30`: все роли видны, камера в конечной позе —
  у `push` это масштаб `to`, у `breathe` ≈1) и снимает PNG ровно размером холста (1080×1920 / 1080×1350 / 1080×1080) в
  `<batch>/stills/<id>.png`. Видео не рендерится; повтор перезаписывает PNG и QA выбранных ID.
- Пишет `stills/qa.json` (по ID) и `stills/<id>.layout.json` (DOM-замер, время кадра, камера); OCR-кропы и повторы —
  в `stills/qa-frames/`. Печатает JSON QA. Код выхода: 0 — все выбранные PASS, 5 — нет FAIL, но есть UNVERIFIED, 4 — есть FAIL.
- Неизвестный `--only` → `unknown_id` (3). Музыка пака не проверяется (у статики её нет).

**Четыре проверки статики** (`rights` и `audio` нет — у статики нет музыки):

| Проверка | Что | FAIL / UNVERIFIED |
|---|---|---|
| technical | полное декодирование PNG (`imagecheck.verify_image`, CRC и inflate каждого чанка) и точный размер холста | битый PNG / не тот размер → FAIL |
| layout | те же DOM-гейты, что у ролика (§10), но в одной финальной позе камеры: шрифт, минимальные размеры, измеренный контраст, safe zone, пересечения, текст носителя внутри поверхности, лицо героя | нарушение → FAIL; L0 → UNVERIFIED |
| copy | spec целиком проходит валидацию (lint, гардрейлы, «free» только в CTA, хеши источников) без музыкального гейта | любой отказ → FAIL |
| text | Windows OCR **всего PNG**; слова привязываются к DOM-строкам ролей тем же пространственным компаратором, что полнокадровая проверка ролика (`compare_spatial`: порядок ролей не важен, сирота/неоднозначность = конфликт), с теми же повторами `x2`/`inv_x2` при layout PASS. L0 — упорядоченное сравнение с ожидаемыми строками | конфликт чтения → **UNVERIFIED, никогда не PASS**; недочитанная строка → FAIL; OCR недоступен → UNVERIFIED |

QA статики привязан к `still_key(spec)` (spec без поля `qa`, поэтому видео-`anim qa` статику не «старит») и к SHA-256 PNG.

**Вердикт и экспорт.** `anim verdict … --still` записывает решение человека с хешем текущего PNG (агент-рецензент с
`claude|codex|agent|assistant` в имени → `human_verdict_required`). Перерендер меняет байты → прежний approve недействителен.
`anim export --batch <dir> --stills` копирует в `export-stills/` **только статики с approve**; у каждой: PNG есть,
QA свежий (`qa_stale` иначе), все четыре проверки PASS (`qa_export_gate` иначе), approve человека на этот хеш
(`human_verdict_required` иначе). Статики без approve (нет вердикта / reject / rework) пропускаются и перечисляются в
`manifest.json → skipped`; ни одного одобренного → `human_verdict_required` (4). Одобренная, но не прошедшая гейт статика
останавливает весь экспорт. Музыкального гейта нет. `manifest.json`: `batch_id`, `media_type: still`, `credits: 0`,
`music: null`, items (spec/media хеши, canvas, template, layout, вариация, видимые роли, qa, human), `skipped`.
Экспорт — внешний шаг: агент запускает его только по просьбе Max.

Проверено живьём 04.10.2026 (Chromium + Windows OCR, staging, BRIEF-31 — нативные раскладки §5.11, `--size 1 --seed 0`,
камера по умолчанию `breathe`): C13 A15 paper 9:16, flat 9:16, flat_record_first 9:16, laptop 4:5; C15 A16 flat/dark 4:5,
notebook 9:16; C14 A04 message 9:16 — PASS по всем четырём проверкам (контактный лист `review31/contact-sheet-final.png`
в staging). Ранее (BRIEF-30) так же проходили C02 A02 photo_scenario 9:16, старые C02 A04 poster, C02 A10 tiles,
C01 A01 object_editorial. Честные UNVERIFIED: сирота «-» на спирали блокнота у варианта `push` (A15 paper, A16 notebook) —
OCR читает пиксели арта; C02 A03 `list`: номера 2/3 OCR не читает (FAIL, как и у ролика, §12 п.6).

Код: `anim_still.py:still_batch`, `qa_still`, `text_check`, `technical`, `record_verdict`, `export_gate`, `export_stills`, `still_key`;
`anim_render.py:ChromiumStates.still`; `anim.py:cmd_anim` (`still`, `album`, `verdict --still`, `export --stills`), `still_caption`.

---

## 5. Шаблоны

Общие элементы редактируемых шаблонов: верхняя полоса с kicker-«пилюлей» (метка направления, например `Spam calls`) и
словесным знаком `PersProtect` (нет в 1:1 и в A06 с носителем), хук (авто-подбор 88–132 px, ≤3 строк), блоки ролей
формулы, CTA над нижней кромкой, honesty-лейблы (например `Illustrative example`) — белые чипы 44 px внизу.
Шаблоны A01–A14 объявляют 9:16, 4:5 и 1:1, A15/A16/A17 — только 9:16 и 4:5; ограничения конкретных layouts — в `layout_ratios`
(BRIEF-31: A15 `paper` и A16 `notebook` — 9:16, A15 `laptop` — 4:5, A04 `message` — 9:16; иначе честный `capacity`).
У нативных раскладок A15/A16 и A04 `message` (§5.11) общего верхнего kicker-ряда нет, `PersProtect` стоит на носителе или в футере.

Видимые роли для C01/C02 (PAS) по замеру `--dry`; формулы роли — §9.

| Шаблон | Что изображает | Видимые роли PAS | Layouts (первый — по умолчанию) | Арт |
|---|---|---|---|---|
| **`A01`** Hero + explanation | хук + 3 карточки | problem, mechanism, offer | `object_editorial` (фон на весь кадр), `hero_split` (фото героя справа, contain), `hero_fullbleed` (фото на весь кадр, face-context-cover, карточки слева с локальными подложками) | background; hero для hero_* |
| **`A02`** Big notification | крупная карточка уведомления «Unknown caller» с иконкой телефона + блоки; `photo_scenario` — большой вопрос на затемнённом фото без телефона и UI (§5.11) | mechanism, offer (`plain_sub`, `photo_scenario`: snapshot `sub`) | `notification_focus`, `plain_sub`, `photo_scenario` | background; background/hero для `photo_scenario` |
| **`A03`** Numbered explainer | нумерованный список 1–4 с последовательной подсветкой | problem, mechanism, offer, proof | `list` (номера), `cards` | background |
| **`A04`** Paper poster | физический носитель с хуком, одной ролью и CTA прямо на поверхности; текст движется вместе с носителем; `message` — фото-кроп телефона сверху, на родном экране отправитель и один светлый пузырь, хук/`sub`/CTA/две метки ниже (§5.11) | offer (FAB — benefit); `message`: sender, message + `sub` | `poster`, `text_only` (без носителя, только отдельным паком), `message` (9:16) | surface: poster, phone, notebook, sticky, letter, laptop, clipboard; `message` — только phone screen |
| **`A05`** Process map | 3–4 узла процесса с иконками и стрелками | problem → mechanism → offer → proof | `stack`, `map`, `numbered_stack` (крупные 01–04), `serpentine`, `photo_band` | без арта; background для photo_band |
| **`A06`** Booklet in hands | буклет: хук на обложке, карточки ниже | problem, offer | `booklet`, `text_only` | surface: booklet 9:16; booklet в руках / на столе 4:5 |
| **`A10`** Service grid | 3 плитки услуги, иконки 128 px | mechanism, offer, proof | `tiles`, `two_plus_one` (2 сверху + 1 во всю ширину), `photo_band` | без арта; background для photo_band |
| **`A13`** Two approaches | две панели «Blocking» vs «Removal requests» | problem, offer | `stacked`, `columns` | background |
| **`A14`** Editorial card | 3 редакционных абзаца | problem, mechanism, offer | `masthead`, `sidebar` (rail 01/02), `paper_editorial` (ink-полоса, зерно бумаги, номера на полях), `photo_band`, `photo_editorial`, `photo_sidebar` (hero contain), `hero_editorial_overlay`, `hero_top_band` (hero cover) | без арта; background для photo_band; hero для photo_editorial/photo_sidebar/hero_* |
| **`A15`** Dossier card | запись «Contact record»: ровно три поля `Name`/`Phone`/`Address`, значения — полосы-маски разной длины (никаких данных текстом), хук, `sub`, CTA, `Illustrative example`; текст напечатан на одном носителе, без карточек внутри карточек (§5.11) | `sub` | `flat` (по умолчанию; один документ, вопрос в шапке), `flat_record_first` (запись сверху, вопрос под ней), `paper` (страница блокнота, 9:16), `laptop` (экран ноутбука, 4:5) | surface: notebook 9:16 для `paper` (обязательно), laptop 4:5 для `laptop` |
| **`A16`** Checklist note | заметка без OS-интерфейса: три содержательных пункта из авторских ролей (у C15 — «We file removal requests.» / «You skip the opt-out forms.» / «We re-check every 30 days.»), нейтральные точки/открытые кружки вместо галочек, хук, `sub`, CTA; без белых карточек (§5.11) | item_0, item_1, item_2 | `flat` (по умолчанию), `dark` (тёмная заметка во весь кадр: пункты на линии процесса, тезис ниже), `notebook` (всё напечатано на странице, 9:16), `paper` — **style-only алиас `flat`** (те же боксы + зерно бумаги; не композиционный тест) | surface: notebook 9:16 для `notebook` |
| **`L0`** Legacy flat | одобренная плоская статика из `out/`, движется весь кадр | текст впечён, не редактируется | `flat` | — |

### Семантические требования (отказы на этапе компиляции, код 3)
- **A05, A10:** только формула PAS с ролями `mechanism` и `offer`; `proof` обязан быть зарегистрированным сервисным
  перепроверочным утверждением (`service_proof`: `We re-check every 30 days.`), иначе `semantic_proof`; минимум 3 узла
  (`missing_role`). У A05 `proof` может отсутствовать (3 узла). BAB/HSO/FAB/contrast → `incompatible_cell`.
- **A13:** только PAS, и `problem` должен быть ровно `Blocking hides one caller.` (`panel_semantics`); BAB/contrast в
  `role_map` объявлены, но кодом отклоняются.
- **A04/A06 без носителя** (layout не `text_only`, совместимого surface-арта нет) → `missing_surface`.
- **Layout требует hero**, а арт не hero → `missing_hero`; требует background с photo-band ROI → `missing_art`/`missing_art_roi`.
- **`text_only` с артом** → `incompatible_layout` («text_only needs a separate no-art pack»).
- **`layout_ratios`**: A05 `photo_band`/`map`/`serpentine`, A10 `photo_band`/`two_plus_one`, A14 `photo_band` — только
  9:16 и 4:5; в 1:1 → `capacity: … is not supported at approved text sizes` (код 3).

### Раскладки героя (hero kind)
- `hero_fullbleed` (A01), `hero_editorial_overlay`, `hero_top_band` (A14): контракт `face-context-cover/v1` — фото
  кадрируется так, чтобы всё лицо (`face_roi`) оставалось внутри видимой области с отступом 16 px; контекст можно обрезать.
  Невозможно → `hero_crop`. На preflight проверяется, что лицо не обрезано на крайних точках движения камеры и не перекрыто
  ни одним текстовым слоем → иначе `hero_geometry` (код 4). Хук и блоки получают локальные непрозрачные подложки.
- `hero_split` (A01), `photo_editorial`, `photo_sidebar` (A14): фото вписывается (contain) по `hero_bbox`.
- Hero подходит, только если persona записи принадлежит концепту и шаблон есть в `allowed_families`. Для C01/C02 (P1) —
  только `art_12`/`art_13` (woman_55, кухня).

### Носители (surface kind)
Текст A04/A06 живёт в группе `surface:<art_id>`: фото носителя и текст двигаются одной аффинной матрицей; текст должен
оставаться внутри зарегистрированного прямоугольника `surface_norm` с отступом 16 px на всех кадрах, регистрация ≤2 px.
A04 масштабирует носитель от его пустого прямоугольника (ширина до 760 px). Поддерживается только фронтальный
прямоугольник: перспектива/скос при регистрации отклоняются (`unsupported_surface_geometry`), гомографии нет.

### Честные отказы — когда ждать (замер `--dry` для C02, 04.10.2026)
- `capacity` (код 4, A05/A10/A14) или `overflow` (код 4, остальные шаблоны) — текст не помещается при минимальных
  размерах: C02 H020 («Uncomfortable truth…») не влезает хуком в A03 (`overflow: hook at minimum 88`); A04 laptop 9:16 и
  A04 в 1:1 (poster, phone) — overflow; A04 phone 4:5 — пропускается в `--vary art`; A14 `photo_editorial` 9:16 —
  capacity; A14 hero_* 4:5/1:1 — capacity.
- `hero_geometry` (код 4): A14 `hero_top_band` 9:16 — «face covered by hook», `hero_editorial_overlay` 9:16 — «face
  covered by editorial_0». Итого A14 hero_* для C02 сейчас не собираются ни в одном ratio. A01 `hero_fullbleed` (все ratio)
  и `hero_split` проходят.
- Проходят: A06 `booklet` 9:16/4:5/1:1 (4:5/1:1 — буклет в руках, `--vary art` даёт «на столе»); A04 4:5 `--vary art` →
  poster, notebook, sticky, letter; showcase 9:16 и 4:5.
- Шрифт и текст не уменьшаются и не подменяются: что не влезает — отказ. Вместимость зависит от комбинации
  концепт × хук × шаблон × layout × ratio × арт × стиль; единственный надёжный способ узнать — `--dry`.

### 5.10 L0 — одобренная статика
`--template L0 --source <item_id> --concept <тот же концепт>`: ищется `out/*/approved.txt` с этим ID, PNG
`out/<batch>/img/<id>.png`; `concept_ref` статики обязан совпасть с `--concept` (`legacy_concept_unverified`).
Кадр движется целиком (`motion_scope=frame`), только breathe/push/drift/none (`legacy_effect`). Стиль/тайминг/шрифт/цвет —
только дефолты (`legacy_not_editable`); `--vary` только `music`, `motion`, `duration_s`. Изображение вписывается
object-fit cover — выбирать `--ratio` как у исходной статики. Copy статики проходит тот же lint. QA: OCR полного кадра
без robust-повторов, layout всегда UNVERIFIED («legacy text bounds require pixel review») → **production-экспорт L0
невозможен**, только прототип.

### 5.11 BRIEF-30/31: UI-шаблоны A15/A16 и раскладки `photo_scenario`/`message`

Форматы, которые конкуренты держат по 90–200 дней (REVIEW-30 P02–P04, P06), сделаны HTML-шаблонами, а не просьбой к модели
картинки: текст точный и измеряется в DOM. **BRIEF-31 (REVIEW-31 §3):** у A15, A16 и A04 `message` герой — сам носитель
(страница, экран, заметка): текст напечатан на нём, один материал на носитель, никаких белых карточек внутри карточек,
внешней обвязки минимум (`anim_layout.py:native_ui_layers`). Минимумы прежние: хук ≥88 px (≤3 строк, авто-подбор), поля,
`sub`, sender, message, CTA ≥46, honesty 44, `PersProtect` 36. Шрифт не уменьшается и роли не прячутся: не влезает в DOM —
честный `capacity` (код 4). Все строки — только из снимка концепта, авторских ролей и `ui_strings` и проходят `lint_copy`.
Галочек, статусов «removed/verified/done», данных в полях нет: значения полей — полосы-маски (фигуры) разной длины.

- **A15 `flat`** (по умолчанию): один светлый документ (9:16 `B(90,300,900,1000)`, 4:5 `B(90,110,900,906)`), на нём
  `PersProtect`, хук-шапка, `Contact record`, три поля с масками, `sub` (место под 4 строки); CTA и `Illustrative example` —
  футер под документом. **`flat_record_first`** — тот же документ, но запись сверху, вопрос под ней (отдельная
  композиция, а не смена цвета). Обе — 9:16 и 4:5.
- **A15 `paper`** (только 9:16, обязателен `art_22` блокнот): хук, запись и весь `sub` напечатаны на зарегистрированной
  странице (отступ ≥34 px), CTA и метка — под страницей. 4:5 → `capacity` (страница `art_23` не вмещает хук + запись + `sub`
  на минимумах); без арта → `missing_surface` (прежней «карточки на бумажном зерне» нет).
- **A15 `laptop`** (только 4:5, `art_29`): `Contact record` и поля — прямо на экране, без внутренней карточки; хук — над
  крышкой на светлой полосе-материале во всю ширину (растение арта иначе роняет контраст хука ниже 3:1), `sub`, CTA и метка —
  на светлом футере под основанием, `PersProtect` справа в строке метки; рамка экрана и основание видны. 9:16 → `capacity`
  (зарегистрированный экран низкий; новый кроп — отдельная задача).
- **A16 `flat`**: текст на холсте без карточек — хук, три пункта с нейтральными точками (точка по центру строки: высоко
  посаженную точку OCR читает как апостроф), `sub`, CTA, метка. **`dark`**: весь холст — тёмная заметка; тонкая вертикальная
  линия с открытыми кружками, пункты сверху, тезис-хук ниже. **`notebook`** (только 9:16, `art_22`): всё напечатано на
  странице, без `note_card` и тёмной подложки `sub`; 4:5 → `capacity`.
- **A16 `paper` — style-only алиас `flat`** (`template.json → style_only_layouts: {"paper": "flat"}`): те же боксы плюс
  бумажное зерно фона. Это **не** композиционный тест: `--vary layout_variant` его не предлагает (и `flat` от базы `paper` —
  тоже), `anim capabilities` показывает поле `style_only_layouts`. Явный `--layout-variant paper` по-прежнему работает.
- **A04 `message`** (только 9:16, `art_20`): фото-кроп сверху (viewport `B(0,300,1080,660)`); арт масштабируется одним
  коэффициентом так, чтобы экран был ≥400 px и фото закрывало кроп во всю ширину (у `art_20` экран ≈455 px); на родном экране —
  `sender` (46 SemiBold) и **один** светлый пузырь `message` (46 Regular, ≤5 строк, высота по строкам), промежуточной карточки
  нет. Ниже фото — хук, полный `sub`, CTA, `Illustrative example` и `Dramatization` (обязателен), `PersProtect` справа в
  последней строке; всё заканчивается до y1560. Ссылок, сумм, QR, кнопок и чужих брендов нет. 4:5 и 1:1 → `capacity`.
- **A02 `photo_scenario`** (BRIEF-30, не менялся): зарегистрированное фото (background или hero — тогда действуют правила
  лица §5) под полупрозрачным затемнением, хук-вопрос и строка `sub` на непрозрачных подложках, CTA, `Illustrative example`;
  без рамки телефона, статус-бара и кнопок. 9:16, 4:5 (1:1 → `capacity`).
- **Ротации:** A15/A16 не входят в `--template auto` и `--vary template`; `photo_scenario`/`message` не предлагаются в
  `--vary layout_variant` пакам со старой раскладкой базы — существующие наборы не меняются. Раскладки нового шаблона
  сравниваются отдельными паками (`--layout-variant laptop` …): `--vary layout_variant` от базы без арта к раскладке с
  носителем честно отказывает `missing_surface`.
- **Отказы (замер `--dry --seed 0`, 04.10.2026, после BRIEF-31):** нет нужного носителя → `missing_surface` (код 3);
  несовместимый (не из `art_ids` раскладки) или арт у раскладки без арта → `incompatible_art`; раскладка не поддерживает
  ratio → `capacity: <T>/<layout>/<ratio> is not supported at approved text sizes` (код 3); текст не влез в DOM → `capacity`
  (код 4). Проходят: C13 A15 flat и flat_record_first 9:16/4:5, paper 9:16, laptop 4:5; C15 A16 flat/paper/dark 9:16/4:5,
  notebook 9:16; C14 A04 `message` 9:16; C02 A02 `photo_scenario` 9:16/4:5; C02 A15 flat 9:16/4:5. Отказывают: A15 paper 4:5,
  A15 laptop 9:16, A16 notebook 4:5, A04 `message` 4:5/1:1, A02 `photo_scenario` 1:1 (`capacity`); A15/A16 1:1
  (`incompatible_ratio`); C02 A16 (`missing_role: item_0`); C14 A04 `poster` 9:16 (`capacity: kicker` — метка направления
  «Phishing / fake sites» не влезает).

**Черновые концепты C13–C15** (статус `draft`: текст ревью, не одобренный Max; `content_ready=false`):

| ID | Для чего | Хук | `sub` / роли | CTA и лейблы |
|---|---|---|---|---|
| `C13` | A15 досье-карточка (P04) | H087 «How did that caller know your name?» | «People-search sites may list contact details. We file removal requests for you.» | Check your email free · Illustrative example |
| `C14` | A04 `message` (P03) | H077 «I almost paid a fake toll text.» | «An email check shows known breach exposure, not whether a message is safe.»; `sender` Road Notice, `message` «Toll payment reminder. Please review the details.» (REVIEW-31 §4, без «/») | Check your email free · Illustrative example + Dramatization |
| `C15` | A16 чек-лист (P06) | H129 «We file the requests. You don't.» | «Removal requests filed for you. Re-checked every 30 days.»; пункты (REVIEW-31 §4, основной вариант) «We file removal requests.» / «You skip the opt-out forms.» / «We re-check every 30 days.» | Check your email free · Illustrative example |

C13 — направление `spam_calls`, как у H087 в банке и в REVIEW-30 P04 (а не `data_brokers`, как предлагал BRIEF-30): межнаправленческих
исключений для хуков нет. C14 — направление `fake_sites`, сцены с этим направлением в библиотеке нет, поэтому у него явная адаптация
`scene_angle_adaptation` для базовой сцены (только draft, только базовая сцена, с причиной; отпадает, как только появится сцена
с направлением — §1 [concepts-packs.md](concepts-packs.md)).

Код: `presets/anim/templates/*/template.json`; `anim_layout.py:layers`, `ui_layers`, `native_ui_layers` (BRIEF-31), `UI_LAYOUTS`, `read_photo_roi`, `metadata`;
`presets/anim/template.js` (флаги нативных слоёв `native_text`, `native_canvas`, `process_line`, `open_circle`, `clip_viewport`); `anim.py` (`style_only_layouts` в ротации и `anim capabilities`); `anim_art.py:layout_policy`, `hero_mapping`, `surface_box`, `contract`; `anim_qa.py:hero_geometry_issues`; `anim_render.py:ChromiumStates.measure`; `anim.py:legacy_source`.

---

### 5.12 BRIEF-34: A17 доска задач и акцент полей A15

**`A17` / `board`**, только 9:16 и 4:5, без арта: две самостоятельные области «Blocking» и «Removal requests»,
общая строка механизма и отдельный нижний CTA email. Карточки приходят по очереди и остаются. Нет рангов F/S,
баллов, failed-состояний, галочек и исчезновения данных. CTA отделён от обеих областей отступом и линией;
`free` относится к email-проверке. Хук, kicker, PersProtect, названия областей и `Illustrative example` видны с первого кадра.

Шаблон требует авторские роли PAS `left_item`, `mechanism`, `right_item_0`, `right_item_1`.
`left_item` связан с зарегистрированной семантикой «Blocking hides one caller.»; отсутствующие роли/метка дают
`missing_role`, чужая семантика — `panel_semantics`, арт — `incompatible_art`, переполнение — `capacity`/`overflow`.
1:1 не заявлен: `incompatible_ratio`; шрифт ради вместимости не уменьшается ниже действующих минимумов.
A17 не входит в `auto` и `--vary template` старых паков.

**C16 — draft**, H082 дословно из банка «Blocking hides one caller. Not your number.» (`spam_calls`, SA, P1),
формат `alert_card`, dossier A19 (делегирование removal requests). Авторские роли:
«Blocking hides one caller.» / «People-search sites may list personal details.» /
«We file removal requests for you.» / «We re-check every 30 days.»; CTA «Check your email free»,
метка «Illustrative example». Это иллюстрация задач, не найденные данные или завершённое удаление.

Для A17 `board_timing` задаёт накопительное появление left → mechanism → right 0 → right 1 → CTA:
при 20 с — 1.5 / 4.5 / 7.5 / 10.5 / 13.5 с, при 15 с — 1.125 / 3.375 / 5.625 / 7.875 / 10.125 с.
Этот порядок действует у A17 при любом timing profile, включая `overview`; `slow20` по-прежнему требует 20 с.
`pop` меняет способ появления, остальные режимы используют `text_slide`; удержание каждого текста ≥4 с.

**A15:** при любом профиле кроме `overview` акцент Name → Phone → Address использует существующий
`sequential_highlight`; времена берутся из профиля (`slow20`: 1.5 / 4.5 / 7.5, `hook_intro`: 1.5 / 3.5 / 5.5,
`paced15`: 1 / 3 / 5). Поля и все три маски остаются видимыми с нулевого кадра; подсветка меняет только фон
названия поля, без букв вместо масок и без found/deleted-состояний. Работает в `flat`, `flat_record_first`,
`paper`, `laptop` на уже поддерживаемых ratio. При `overview` слои, планы и кадры прежние.
Конфигурация: A15 `field_highlight` (`order`, `fade_s`), A17 `board_timing` (`order`, `at_s_20`).

Изменение общего JS/CSS меняет `template.sha256` всех шаблонов: старый замороженный пак требует нового
`anim pack`, иначе `template_tamper`. Это не изменение старой копии или геометрии.

## 6. Стиль, тайминг, движение

**`profiles.json`**
- `font_profile`: `standard` (хук до 132, body 46, вес 600), `bold` (body 48, вес 700), `compact` (хук до 120, вес 400).
- `color_profile`: `brand_light` (фон surface_alt, текст ink), `brand_dark` (фон ink, текст white), `accent_soft`.
- `style_profile` (поверх цвета): `light` (kicker-пилюля, CTA brand_white, маркер-выделение фразы), `ink-dark` (тёмный фон,
  eyebrow, CTA «printed», без маркера), `accent` (фон accent_light, CTA ink_on_accent), `photo-dark` (белый текст на ink,
  требует арт). Смена, которая не меняет видимых пикселей, → `no_visual_change`.
- `timing_profile`:

| Профиль | Появление блоков | CTA | Примечание |
|---|---|---|---|
| `overview` | весь текст с 0 с; подсветка по шагу 2.5 с | с 0 | по умолчанию |
| `hook_intro` | 1.5 / 3.5 / 5.5 / 7.5 с | с 0 | |
| `paced15` | 1 / 3 / 5 / 7 с | pop 7.5 с | любой шаблон |
| `slow20` | 1.5 / 4.5 / 7.5 / 10.5 с | pop 11.5 с | только `--duration-s 20` |

A03/A05/A10/A13 — последовательная подсветка (`sequential_highlight`, fade 0.3 с), у A10 блоки всегда видны с 0;
A01/A02/A04/A06/A14 при не-overview — выезд снизу (`text_slide`, 0.35 с, 20 px); hero-раскладки при не-overview — выезд
с 0.5 с шагом 2 с.

**Камера (`--motion`):** `breathe` (масштаб 1→1.05→1, период 15 с), `push` (плавный наезд до 1.05), `drift` (масштаб 1.04
со сдвигом ±2%/±1%), `none`; `pop`/`slide` — камера стоит, а блоки появляются `text_pop` (0.25 с, масштаб 0.92→1) /
`text_slide`. На паке без арта (сплошной фон) breathe/push/drift/none визуально идентичны → в `--vary motion` остаются pop/slide.

Код: `presets/anim/profiles.json`; `anim_compile.py:camera`, `motion_value`, `validate_motion`, `keyframes`, `layer_keyframes`; `anim_layout.py:layers` (тайминг), `style_tokens`, `visual_style_signature`; `anim_render.py:camera_filter`, `sprite_filter`.

---

## 7. Текст: только из снимка концепта

Агент текст не пишет и не правит: флага для своей копии нет, spec отклоняет любую строку, которой нет в источниках
(`unknown_string_slot_or_copy_tamper`).

Источники слотов:
- `hook`, `sub`, `cta`, `labels` — снимок концепта (`concepts.resolve_snapshot`); хук обязан совпасть с текстом банка
  хуков для `hook_id` из `hook_ids` концепта (`source_tamper`);
- `kicker` — метка направления (`angles[...].label`);
- роли формулы (`problem`, `mechanism`, `offer`, `proof`, `before`, `after`, `feature`, `advantage`, `benefit`, `story`) —
  авторские `static_formula_roles` направления, переопределённые концептом. Набор по формуле: PAS — problem/mechanism/offer/proof;
  BAB и contrast — before/after/offer; FAB — feature/advantage/benefit; HSO — story/offer/proof. Нет роли → `missing_role`;
- `ui_*` — строки шаблона: `PersProtect`, `Unknown caller`, `Blocking`, `Removal requests`, порядковые `1–4`/`01–04`;
  у A15 — `Contact record`, `Name`, `Phone`, `Address`;
- роли вне формулы (BRIEF-30): `item_0..item_2` (A16) и `sender`/`message` (A04 `message`) — тоже авторские
  `static_formula_roles` концепта/направления, тот же хеш `roles_sha256` и те же гейты. Обязательны только там, где их требует
  `role_map`/`layout_role_maps` шаблона; в старых шаблонах набор copy не меняется;
- концепт может задать `cta` (только из фиксированного набора CTA) и `copy_labels` (только `Illustrative example`/
  `Dramatization`, добавляются к обязательным лейблам, ничего не заменяют) — проверяет `validate_concepts`.

Что попадает в кадр, решает `role_map` шаблона; остальное фиксируется в `visible_role_manifest.omitted_roles`
(`reason: template_role_map`). Пример C02: в A04 видна только `offer`, в A03 — четыре роли.

Гейты каждого слота (`lint_copy`, код 2 при нарушении):
- пустая строка, HTML-тег, URL, `\N`, NUL → `free_text`;
- слова «free»/«no cost»/«complimentary»… — **только в слоте `cta`** и только `Take the free check` или
  `Check your email free` (с точкой или без) → иначе `free_scope`;
- блокирующие правила `lint.lint_item` (например story без `Dramatization` → `dramatization`);
- `check_guardrails`: бренды, запрещённые обещания и **любые числа**, кроме чисел из `proof_points` направления (хук-исключения в
  anim нет). Поэтому C01 H004 («3 years blocking…») отказывает `number:3` (код 2), а `--allow-risky`, упомянутый в
  сообщении, у `anim` отсутствует. Порядковые `ui_number_0..3` со значениями 1–4/01–04 — структурные, не статистика.

Режимы и смысл вариаций: `test` — меняется одна ось, остальное заморожено (атрибуция `variation.changed`,
`derived_changed`, `locked`); `showcase`/`--matrix` — совместные изменения, `interaction=true`, выводы о причине не делать.

Код: `anim_compile.py:copy_from_sources`, `lint_copy`, `_validate_spec`, `FORMULAS`; `anim.py:resolve`, `attribution`; `lint.py:FREE_RE`, `lint_item`; `prompt_builder.py:check_guardrails`.

---

## 8. Фоны и носители: `assets/anim_art/registry.json`

Схема `persprotect.anim-art/v1`, сейчас **32 записи**: 9 background (S01, S02, S04, S05, S08, S15; 9:16 и 4:5),
17 surface (poster 9:16/4:5, booklet 9:16; phone, notebook, sticky, letter, laptop, clipboard — 9:16 и 4:5;
booklet в руках и на столе — 4:5), 6 hero (P1 woman_55 кухня 9:16/4:5; P3 man_48 за столом и через плечо 9:16/4:5).
Все — из уже оплаченных генераций (provenance с job_id и go Max); `anim` новый арт не генерирует.

Поля записи: `art_id`, `file` (`assets/anim_art/<id>.png`), `sha256`, `size` [w,h], `ratio` (9:16/4:5/1:1, допуск 1%),
`kind` (`background|surface|hero|object`), `scene`, `provenance` (непустой объект), `text_free` (OCR и визуальная
проверка), `allowed_families` (шаблоны), и по виду:
- hero: `hero_bbox`, `face_roi`, `focal_point` [x,y], `negative_space_roi` (нормированные 0..1; фокус и лицо внутри
  hero_bbox), `persona_id` (ключ `presets/personas.json`), `casting_label`; бывает `roi_history` (прежние ROI с причиной);
- surface: `surface_norm` [x,y,w,h]; новые — ещё `corners` [TL,TR,BR,BL] ровно по прямоугольнику и `transform: affine`;
- object: `alpha_bbox`, `color_mode: RGBA` (сейчас ни один шаблон object не использует);
- background: `negative_space_roi` (у старых 12 — свободное поле `negative_space`).

**Выбор арта (`compatible`)**, стабильный порядок: для 1:1 берётся 4:5. Кандидат должен иметь `kind` из разрешённых для
layout и шаблон в `allowed_families` (если поле есть). Surface — если ID в `art_selection.surfaces[шаблон]` или шаблон в
`allowed_families` (ранг 0). Background/hero — если `scene` совпадает со сценой/`alt_scenes` концепта (ранг по порядку)
или направление концепта есть в `art_selection.scene_angles[scene]` (ниже). Hero — ещё и persona из концепта. `photo_band` —
только ID из `art_selection.photo_bands` (art_00, art_08 — сцена S01 с телефоном). Базовый арт = первый кандидат,
`--art` = явный выбор. Смена шаблона в паке сохраняет арт; другой вид арта — отдельный пак.

### Команды
- `anim art list` — все записи (JSON). `anim art inspect --art <id>` — запись + целостность (SHA-256, PNG, размер,
  ratio, контракт вида; для object — сверка alpha bbox). Только чтение, код 0; неизвестный ID → 3.
- `anim art verify [--art <id>]` — то же + **OCR**: любая строка текста → FAIL (если нет reviewed-исключения с тем же
  сырым OCR); OCR недоступен → UNVERIFIED. Коды 4 / 5 / 0. Не пишет файлов.
- `anim art add` — офлайн-подключение нового PNG (только Claude по поручению; существующие ID не заменяются):

```
python factory.py anim art add --file assets/anim_art_incoming/new.png --kind hero --ratio 9:16 \
  --roi roi.json --art-id art_34_hero_P1_... --scene S01 --families A01,A14 --provenance provenance.json \
  --persona-id woman_55 --casting-label "P1 · woman 60-72 (casting metadata, not drawn)" \
  --visual-checked --visual-by "<кто смотрел>" --visual-note "<что проверено: нет текста/логотипов, лицо целиком…>" \
  [--text-review review.json]
```

| Поле | Требование |
|---|---|
| `--file` | PNG внутри `factory/assets/anim_art_incoming/`, иначе `art_incoming` |
| `--kind`, `--ratio` | hero/object/surface/background; 9:16/4:5/1:1 |
| `--roi` | JSON-строка или путь к JSON; ключи **ровно**: hero — `hero_bbox, face_roi, focal_point, negative_space_roi`; surface — `surface_norm, corners`; object — `alpha_bbox`; background — `negative_space_roi` |
| `--art-id` | `[A-Za-z0-9_-]+`, не занят (`duplicate_art`) |
| `--scene` | строка; для background/hero должна совпасть со сценой концепта или быть в `art_selection.scene_angles` с нужным направлением — иначе арт никогда не выберется (`art_selection.json` командой не меняется) |
| `--families` | через запятую из A01…A16 (не L0), без повторов |
| `--provenance` | непустой JSON-объект (провайдер, модель, job_id, кредиты, кто дал go) |
| `--visual-checked`, `--visual-by`, `--visual-note` | обязательны; OCR-пустота не заменяет визуальную/анатомическую проверку и проверку кропа |
| `--persona-id`, `--casting-label` | для hero обязательны (`art_persona`) |
| `--text-review` | только для reviewed-исключения (ниже) |

Проверки по порядку: Windows OCR (нет OCR → код 5; есть текст без `--text-review` → `art_contains_text`, код 4),
PNG/размер, контракт вида (object: 8-bit RGBA без interlace, с прозрачностью, alpha bbox совпадает с декодированным ±1 px;
surface: углы ровно по `surface_norm`), целостность пикселей; затем под блокировкой копия в `assets/anim_art/<id>.png` и
запись в реестр. Печатает запись, код 0. Права/одобрение арт этим не получает.

**Запрет текста в фоне и `reviewed_false_positive`.** Любой OCR-хит в арте блокирует. Единственное исключение — явный
`--text-review` JSON политики `reviewed-false-positive/v1`: `decision: reviewed_false_positive`, `asset_sha256`/`size` того
же PNG, именованный `reviewer` (не auto/visual flag/unknown), `reason`, `at` с часовым поясом; три полнокадровые попытки
`original`, `x2`, `inv_x2` с фиксированными transform, PNG-доказательствами внутри `factory/assets/`, их хешами,
`source_sha256`, структурным сырым OCR (`windows.ocr-geometry/v1`, слова с bbox) и `raw_ocr_sha256`; по каждому слову —
решение `non_text_texture`, причина, `readable_text: false`; тайлы `tile_edge_px` 512–768 с перекрытием 64–96, ровно по
фиксированной сетке и покрывающие весь ассет; `native_resolution_inspected` и `disputed_tiles_inspected` = true.
Входящий OCR должен побайтно совпасть с `attempts[0].raw_ocr`. Изменённые пиксели/хиты/хеши, читаемый текст, нет
рецензента/покрытия → `art_text_review` (код 3). Визуальный флаг исключения не даёт. Сейчас ни у одной записи review нет.

Код: `anim_art.py:load`, `record`, `verify`, `reference`, `compatible`, `select`, `validate`, `add_art`, `contract`, `alpha_bounds`; `anim_art_review.py:validate_review`; `presets/anim/art_selection.json`.

---

## 9. Музыка: `assets/music/registry.json`

Поля трека: `track_id`, `title`, `artist`, `file`, `sha256`, `source`, `source_url`, `license_name`, `license_version`,
`license_file` (`licenses/<id>.txt`), `license_sha256`, `license_evidence` (`full_local_text` | `summary_only`),
`obtained_at`, `paid_ads_allowed`, `platforms`, `attribution`, `content_id_note`, `status`, `approved_by/at/note`,
`expires_at`, измерения `duration_s`, `integrated_lufs`, `true_peak_dbtp`, `suggested_offset_s`, `decoded_sha256`.
Пути хранятся относительно папки реестра. Статусы: `prototype_only`, `pending_rights`, `approved`, `expired`, `blocked`.

**Сейчас 4 трека Mixkit (`mixkit_1210` по умолчанию, `mixkit_130`, `mixkit_132`, `mixkit_138`), все `prototype_only`,
`license_evidence: summary_only`, `paid_ads_allowed: false`, измерения пустые (`suggested_offset_s: 0`). Одобренных — 0.**

Почему экспорт без одобренного трека не выпускается: production-гейт требует `approved` + `paid_ads_allowed` + `meta` в
platforms + доказательство одобрения человеком + полный локальный текст лицензии + не истёк. Сводка лицензии прототипа
полного текста не заменяет. QA-проверка `rights` — та же production-проверка, поэтому она FAIL у всех нынешних роликов.

Важно: `blocked` и `prototype_only` треки по-прежнему можно ставить в пак, рендерить и экспортировать прототипом — статус
проверяется только production-гейтом. Обычный `anim pack` (test, `--matrix`) проверяет целостность файлов **всех** треков реестра (`music_tamper`);
`--mode showcase` и `anim render` — только выбранного трека.

### Команды
- `anim music list [--approved] [--platform meta]` — список (с `--approved` — только approved для платформы).
- `anim music inspect --track <id>` — запись, целостность и свежие измерения (ffprobe/ffmpeg: длительность, LUFS, TP,
  самое громкое 15-с окно, хеш PCM). Реестр не обновляет.
- `anim music audit [--batch <dir>]` — production-проверка всех треков (или треков пака); любой не-PASS → код **6**.
- `anim music import --file <аудио> --license-file <полный текст лицензии> --track-id <id> --title … --artist …
  --source … --source-url … --license-name … --license-version … [--paid-ads-allowed] [--platforms meta]
  [--attribution …] [--content-id-note …]` — офлайн: файл лицензии непустой, измерения ffmpeg, копии в
  `assets/music/<id>.<ext>` и `assets/music/licenses/<id>.txt`, статус `pending_rights`, `license_evidence: full_local_text`.
- `anim music approve --track <id> --by <человек> --note <основание>` — **только по явному решению Max**. Отказ (код 6),
  если `--by` похож на агента, лицензия не полная, нет `paid_ads_allowed` или `meta`.
- `anim music block --track <id>` — статус `blocked`.

Путь к первому production-ролику: Max даёт лицензированный трек и текст лицензии → `music import … --paid-ads-allowed
--platforms meta` → Max сам решает → `music approve --by max --note "…"` → `anim pack … --track <id>` (или новый пак) →
render → qa (rights PASS) → `verdict approve` от Max → `export`.

Код: `anim_music.py:load`, `save`, `track`, `verify`, `export_gate`, `import_track`, `set_status`, `inspect_file`, `decoded_identity`, `STATUSES`.

---

## 10. QA: что проверяется

Статус проверки: `PASS` (нет проблем и доказательство есть), `FAIL` (объективное нарушение), `UNVERIFIED` (доказательства
не хватает: нет OCR/декодирования, конфликт чтения). Сводка: FAIL, если есть FAIL; PASS, только если всё PASS; иначе
UNVERIFIED. `recovered` — флаг сэмпла, статус при этом PASS.

| Проверка | Что именно | FAIL / UNVERIFIED |
|---|---|---|
| **technical** | ffprobe: 1 видеопоток h264 yuv420p, нужный размер, SAR 1:1, ровно 30 fps, длительность ±1 кадр, число кадров = длительность×30; 1 аудиопоток AAC 48 kHz stereo, той же длины; полное декодирование `-xerror` с signalstats (пустые кадры YMAX−YMIN<2); `moov` до `mdat` | нарушение → FAIL; нет данных signalstats → UNVERIFIED |
| **audio** | `loudnorm` по готовому MP4: −19…−16 LUFS, true peak ≤ −1.5 dBTP; `silencedetect` −60 dB/0.5 с по секундным окнам | вне диапазона/тишина → FAIL; нет замера → UNVERIFIED |
| **layout** | по DOM-замеру рендера: набор текстовых элементов; шрифт Geist; минимальные размеры (хук 88, body 46, kicker 38, CTA 46, label 30, honesty 44 px на 1080); измеренный по пикселям контраст (хук ≥3; остальные ≥4.5; CTA ≥3 при ≥32 px или bold ≥24 px); DOM-текст = copy; маркер позади букв; доказательство авто-подбора хука (max размер, следующий не влезает, ≤3 строк); переполнение; число строк; все боксы в safe zone `placements.json` на крайних точках камеры (с учётом выезда); текст носителя внутри поверхности с отступом 16; пересечения текстов; удержание ≥4 с; лицо героя | нарушение → FAIL. Предупреждения (не блокируют): хук <10% safe-зоны, плотность смысла вне 0.40–0.75, пустая вертикальная полоса >18%. L0 → UNVERIFIED |
| **copy** | spec целиком проходит валидацию (включая `lint_copy`, хеши источников) | любой отказ → FAIL |
| **text** | OCR по декодированным кадрам: (1) кроп каждой роли в моменты 0, 0.1, 0.5, 0.75, 1, 1.5, 3 с, середина, финал, после каждого появления, пик breathe; (2) мобильная проверка — кадр уменьшается до 360 px по ширине: хук, CTA, лейблы в 0/0.5/1.5 с, все роли в финале; (3) полнокадровый OCR в те же моменты с привязкой слов к DOM-строкам | см. ниже |
| **rights** | production-проверка трека (§9) | прототипный трек → FAIL |

### Правила OCR (text)
- Движок — Windows OCR en-US; сравнение точное по токенам (регистр и пунктуация игнорируются). Единственный допуск —
  `AI↔Al` в строках с «AI-generated»/в лейблах, с записью в `tolerances`. Числа и критичные слова не нормализуются.
- **Повторы масштаба/инверсии** (только редактируемые шаблоны, только если layout-гейт PASS и OCR доступен): после
  неудачи оригинала тот же кроп читается в вариантах `x2` (lanczos), `inv_x2` (серый, негатив, ×2) и `x0.5` — последний
  только для хука в полном размере при layout PASS; в мобильной проверке `x0.5` запрещён. Все попытки сохраняются
  (`ocr_original`, `ocr_attempts`, вариант, transform, ошибка, хеши кропа/ожидания/медиа, версия движка/ОС).
- **Конфликт** = в любой попытке есть токен вне упорядоченной подпоследовательности ожидаемого: **лишнее слово, дубль,
  замена** (например 30→90, 01→I) — либо неоднозначные повторы. Тогда `UNVERIFIED`, `reason: ocr_conflict`, даже если
  другая попытка совпала; более поздний пропуск противоречие не стирает.
- **Недочитал → дочитал** (попытка видит часть строки по порядку, а следующая — всю точно) = `recovered: true`, PASS.
- Полнокадровая привязка: слово относится к строке роли, если ≥80% его рамки внутри строки (+8 px). Слово-сирота вне
  ролей или неоднозначное → конфликт (UNVERIFIED). Тонкие SVG-штрихи иконок/стрелок маскируются только как
  дополнительное доказательство: маскированный результат статус не повышает, карточки/фото/носитель/номера не маскируются,
  исчезнувшая после маски «сирота» остаётся UNVERIFIED с пометкой «requires localized pixel review».
- Мобильная проверка: размер ниже минимума ×(360/1080) или выход за кадр → FAIL; расхождение OCR → UNVERIFIED (нужен
  человек, а не провал).
- Если layout-гейт не PASS, все OCR-сэмплы получают его статус (`reason: readability_gate`) — OCR не «лечит» layout.
- Доля повторов >15% в ролике → предупреждение `OCR retry share > 15% in this video` (не блок).
- Структурные порядковые номера (`number_*`, 1–4/01–04) в реальном QA тоже идут через OCR-кроп; DOM-обход только в тестах.

Статика (`anim still`) проверяется отдельно четырьмя проверками без rights/audio — §4a.

### Что блокирует экспорт
Production: любой не-PASS из шести проверок, устаревший QA (spec/MP4 изменились после qa), нет человеческого approve на
этот MP4, музыка без прав. Отдельного механизма снять UNVERIFIED по кадру (ручной waiver) **нет** — любой OCR-конфликт
делает ролик непригодным для production. Prototype: FAIL в technical/audio/layout/copy/text блокирует, UNVERIFIED проходит
с записью в manifest.

Что сказать пользователю: «QA: техника и звук PASS, вёрстка PASS (safe-зоны не подтверждены Meta), текст — N кадров
требуют просмотра человеком (OCR-конфликт ≠ ошибка в ролике), права — прототипная музыка, в рекламу нельзя». QA не
заменяет просмотр MP4 со звуком человеком.

Код: `anim_qa.py:qa_batch`, `technical_qa`, `decode_evidence`, `mp4_faststart`, `audio_qa`, `measure_audio`, `layout_qa`, `readability_issues`, `text_qa`, `mobile_readability_qa`, `spatial_full_frame`, `mask_primitives`, `settled_times`, `aggregate`; `textcheck.py:robust_compare`, `compare_frame`, `compare_spatial`, `check_frame`, `OCR_VARIANTS`, `token_key`; `presets/anim/readability.json`, `placements.json`.

---

## 11. `presets/anim/*` — назначение

| Файл | Что задаёт |
|---|---|
| `templates/<ID>/template.json` | шаблон: `ratios`, `role_map` по формулам, `ui_strings`, `layout_variants`, `default_layout`, `art_kinds`, `no_art`, `art_requirements` (вид арта и ROI на layout; BRIEF-30: `kinds`, `art_ids`, `reuse_families`, `optional`), `layout_ratios`, `layout_role_maps` (роли раскладки), `style_only_layouts` (BRIEF-31: раскладка-алиас → цель с теми же боксами, в `--vary layout_variant` не предлагается), `authored_extra_roles`, `omit_kicker`, `service_proof`, `panel_semantics`, `marker_rule`, `body_target_px`, `version` |
| `templates/<ID>/template.html` | одинаковая обёртка: подключает общие `template.css` и `template.js` |
| `template.js` | весь DOM-конвейер: `fill` (слои из spec), `fit`/`autoFit` (бинарный подбор размера хука, отказ `overflow`/`capacity`), `layout` (замеры строк/слов, эффективные боксы), `state` (режимы растра base/sprite/under/all), `measureContrast` (контраст по пикселям), `primitives`/`primitiveMask` (SVG-маски для QA), `atTime` |
| `template.css` | Geist @font-face, карточки, CTA, бейджи, маркер (`#FFE36E` 55–92% высоты строки, за буквами), подсветка `current`/`past`, зерно бумаги |
| `profiles.json` | `font_profile`, `color_profile`, `style_profile`, `timing_profile` (§6) |
| `readability.json` | минимумы px и контраст по ролям на холсте 1080, маркер, политика `overflow: error` |
| `placements.json` | safe-боксы по ratio: 9:16 `[90,300,900,1260]`, 4:5 `[90,120,900,1110]`, 1:1 `[90,90,900,900]`; статус `unverified_meta_zones` |
| `art_selection.json` | `scene_angles` (какие сцены подходят какому направлению), `surfaces` (носители A04/A06 из старого набора), `photo_bands` (ROI полосы фото для art_00/art_08) |

Все эти файлы хешируются в spec: правка = все существующие паки отказывают, нужен новый pack. Править их может только
разработчик по задаче, не оператор.

Код: `anim_compile.py:template`, `profiles`, `_validate_spec`, `cache_keys`; `anim_render.py:measurement_key`.

---

## 12. Известные ограничения (проверено по коду и `--dry` 04.10.2026)

1. **Production-выпуск = 0.** Все 4 трека `prototype_only`; `anim qa` всегда код 4 из-за rights. Нужен один трек с полной
   лицензией и одобрением Max (§9). Silent-режима нет.
2. **Работающих хуков два.** C01 H004 — copy-гейт `number:3` (код 2); C02 H020 не влезает (overflow/capacity). Поэтому
   `--vary hook` у C02 в A03 обрывает пак (код 4), в A05 даёт только базу; `--matrix` для C01 (код 2) и C02 (код 4) сейчас
   не собирается вовсе — матрица обрывается на первой плохой ячейке.
3. **Face ROI исправлен только данными.** У `art_12` (и art_13/16/17) `face_roi` перемерен 04.10 (`roi_history`); с новым
   ROI A14 `hero_top_band`/`hero_editorial_overlay` честно отказывают во всех ratio (§5). У art_18/19 перемера нет.
4. **A06: книга и руки не защищены.** Обычные body-карточки — overlay и не проверяются на пересечение с силуэтом буклета
   и рук (защищён только текст на обложке); у A06 с носителем пропадают kicker и wordmark.
5. **Нижние 18% и зоны Meta не подтверждены.** `placements.json` прежний (`unverified_meta_zones`): CTA/лейблы 4:5 и 1:1
   могут попадать в нижнюю зону интерфейса; layout PASS это не опровергает.
6. **Номера 01–04 и OCR.** Структурные цифры проверяются OCR-кропом; при правильных пикселях бывает FAIL (пустое чтение),
   отдельного пиксельного контракта для них нет.
7. **Нет ручного снятия OCR-конфликта по кадру.** Сироты в ткани/фоне/стрелках дают UNVERIFIED навсегда → production
   невозможен до доработки (локализованный false-positive record не реализован; есть только для арта).
8. **Масштаб.** Нет `anim produce`/сэмплера, нет пер-ячеечных отказов в matrix, нет `qa --jobs` и OCR-кэша, экспорт
   пака all-or-nothing, album показывает только первые 4 ролика.
9. **Статус концепта не проверяется**: draft-концепты собираются; признак `content_ready` захардкожен на C01/C02.
10. **CLI:** нет `--font-profile`/`--color-profile`; разброс по нескольким осям доступен только через showcase (фиксированный
    набор) или `--matrix`; запрос «варьируй арт, движение и музыку» = три отдельных test-пака.
11. **`object`-арт** ни одним шаблоном не используется; `object_process`/`service_objects`/A11 не реализованы.
12. **Статики (BRIEF-30).** OCR полного PNG честно даёт UNVERIFIED, если в арте есть «буквоподобные» пиксели (спираль
    блокнота при `push`) — снять это можно только другим вариантом/артом, ручного waiver нет. Любая фигура рядом с текстом
    тоже может стать «сиротой»: залитую точку выше середины строки OCR читает как `'` (A16 flat до BRIEF-31) — маркеры
    ставить по центру строки. Экспорт статик берёт только
    одобренные, но вердикт привязан к байтам PNG: повторный `anim still` с другим результатом требует нового approve.
    Hermes `smart_policy` (вне репо) пока не знает `anim still` — разрешение без вопроса добавляет Max.
13. **`_staging23/factory`** содержит незавершённую работу BRIEF-28 (например OCR-кэш `anim_ocr_cache`), в `factory/` она
    не установлена — не описывать как доступное. По `docs/decisions.md` (04.10.2026) BRIEF-28 остановлен: не исполнять без
    нового слова Max.

---

## 13. Расхождения со старыми доками (на 04.10.2026)

✅ Все строки про HERMES.md закрыты 04.10.2026: раздел анимации в HERMES.md переписан по этому документу. Таблица оставлена как история.

| Файл | Что написано | Что в коде |
|---|---|---|
| HERMES.md §Анимированная статика | «A06 4:5/1:1 booklet → missing_surface: носителя нет» | в реестре `art_30_surface_booklet_hands_4x5`, `art_31_surface_booklet_table_4x5` (`allowed_families: A06`); A06 4:5 и 1:1 проходят `--dry` (`anim_art.py:compatible`) |
| HERMES.md | «Hero_split требует зарегистрированный hero ROI; нынешние 12 записей его не дают» | 32 записи, 6 hero; `--template A01 --layout-variant hero_split` для C02 проходит preflight |
| HERMES.md | «Template-owned structural ordinals 1–4/01–04 проверяются по DOM; все остальные строки — OCR» | в реальном QA номера идут через OCR-кроп; DOM-обход только при подменённом `check_frame` в тестах (`anim_qa.py:text_qa`, `if not real_check and …structural`) |
| HERMES.md | «Portrait band A05:170/A10:240/A14:220px» | высота фото-полосы в 9:16: A05 300, A10 330, A14 320; в 4:5 — 220 (`anim_layout.py:layers`, `ph=`) |
| HERMES.md | `--timing-profile overview|hook_intro|slow20` (paced15 упомянут только «у A03») | `paced15` — общий профиль `profiles.json`, доступен любому шаблону (`anim.py:register` choices) |
| HERMES.md | «Для C02 A14 4:5/1:1 может честно отказать» (о hero_editorial_overlay/top_band) | после перемера face ROI отказывают и в 9:16 (`hero_geometry: hero face covered by hook / editorial_0`), т.е. во всех ratio (`anim_qa.py:hero_geometry_issues`) |
| HERMES.md | «короткий laptop может не вместить hook» (как capacity) | причина отказа — `overflow` (код 4): для шаблонов вне A05/A10/A14 DOM-переполнение называется overflow (`anim_render.py:ChromiumStates.measure`) |
| HERMES.md | пример «анимация A03 по C02, варьируй арт, движение и музыку» | в CLI `--mode` по умолчанию `test`, несколько осей → `test_one_axis` (код 3); режима comparisons без `--matrix` CLI не даёт (`anim.py:cmd_anim`, `plan`) |
| HERMES.md | «Заголовок выбирает максимальный Geist в 88–132 px» | верхняя граница = `hook_px` профиля: у `compact` 120 (`anim_render.py:measure`, `font_max_px`) |
| HERMES.md | «старые specs отказываются по version/compiler/hash» | паки v1 падают раньше — `schema: object unknown/missing keys` (код 3), итог тот же (`anim_compile.py:_validate_spec`) |
| HERMES.md (общие правила) | коды выхода «0/2/3/4» | у `anim` есть ещё 5 (UNVERIFIED, preflight/OCR недоступны) и 6 (права музыки) (`anim.py:cmd_anim`, `cmd_music`; `anim_music.py:export_gate`) |
| CLAUDE.md проекта | «A01 герой · … A06 буклет …; честный отказ `missing_surface`, если формат не помещается» | `missing_surface` = нет носителя; «не помещается» — это `capacity`/`overflow` (`anim_layout.py:layers`, `anim_render.py:measure`) |
| REVIEW-28 (staging) | «Шесть ключевых файлов staging совпадают с установленными» | на 04.10 staging-копии anim*.py и textcheck.py отличаются от `factory/` (незавершённый BRIEF-28); описано по `factory/` |
# Дополнение 39: zoom одобренной статики

```powershell
python factory.py zoom batch --ids AIF_001_v1_9x16,AIF_002_v1_9x16 --profile tour --duration 6
python factory.py zoom subtle --from AIF_001_v1_9x16 --model seedance_2_0 --duration 4
python factory.py zoom verdict --manifest out/BATCH/local-manifest.json --id AIF_003_v1_9x16 --value approve --evidence "Max: просмотрены движение и весь текст"
python factory.py zoom export --manifest out/BATCH/local-manifest.json --dest out/export-zoom
```

Профили push/pull_out/pan/tour/punch_in начинают с обзора кадра. Координаты и кроп рассчитываются по тем же 30 fps samples, что используются рендерером. Есть нормализованные OCR-боксы исходника — проверяется весь путь; нет — unchecked, нужен просмотр текста. Только текущий approved PNG с file_sha256. Общий AIF-аллокатор выдаёт новый ID, source_id/source_sha256 и отдельный local-manifest. MP4 не наследует вердикт PNG. Музыка по умолчанию none; JSON музыки должен пройти полный существующий export_gate. Subtle — отдельный платный HF-план 3–5 с, не локальный расход. Эти сценарии не добавляют шаблонов в anim pack. Локальные concat и avatar PiP используют тот же независимый MP4-вердикт/экспорт.
