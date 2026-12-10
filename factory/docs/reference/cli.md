# Справочник CLI (сгенерирован из кода)

> Не править руками: файл пишет `python docs_ref.py` из парсеров `factory.py` и `vif.py`.
> Тест `tests/test_docs.py` падает, если файл отстал от кода. Смысл команд и рецепты — в [docs/README.md](../README.md).
> Запуск: из папки `factory/` — `python factory.py <команда>` и `python vif.py <команда>`.

## factory.py

Команды: `refs`, `refs add`, `refs list`, `refs show`, `refs set-roles`, `refs verify`, `refs import-lessons`, `lessons`, `lessons coverage`, `lessons gaps`, `lessons show`, `compose`, `critic`, `formats`, `formats list`, `formats tried`, `formats untried`, `formats next`, `formats inspire`, `formats draft`, `formats approve`, `formats plates`, `formats render`, `grids`, `grids draft`, `grids approve`, `grids check-set`, `plan`, `pack`, `gen`, `album`, `verdict`, `bind-legacy`, `dupes`, `iterate`, `concepts`, `textcheck`, `redo`, `show`, `ingest`, `gallery`, `csv`, `verdicts`, `jobs`, `status`, `results`, `credits`, `export`, `presets`, `lint`, `hooks`, `capabilities`, `anim`, `anim pack`, `anim render`, `anim still`, `anim qa`, `anim album`, `anim verdict`, `anim export`, `anim music`, `anim music list`, `anim music import`, `anim music inspect`, `anim music approve`, `anim music block`, `anim music audit`, `anim art`, `anim art list`, `anim art inspect`, `anim art verify`, `anim art add`, `anim capabilities`, `learn`, `dossier`, `studio`, `personas`, `personas add`, `cp`, `cp library`, `cp library import-competitors`, `cp library sync-own`, `cp library sync-competitors`, `cp library list`, `cp context`, `cp week`, `cp produce`, `cp critic`, `cp gallery`, `cp close`, `zoom`, `zoom batch`, `zoom subtle`, `zoom verdict`, `zoom export`, `research`, `console`, `lesson-workflow`, `lesson-workflow short-bank`, `lesson-workflow short-plan`, `lesson-workflow experiment`, `lesson-workflow advance`, `lesson-workflow video-experiment`, `lesson-workflow video-collect`, `voice-design`, `voice-design plan`, `voice-design room`, `style-preset`, `style-preset list`, `style-preset plan`, `style-preset submit`, `style-preset merge`, `style-preset fetch`, `style-preset review`, `style-preset status`, `style-preset image-list`, `style-preset image-plan`, `etalon`, `etalon new`, `etalon base`, `etalon base-batch`, `etalon base-link`, `etalon base-ref`, `etalon base-scene`, `etalon fill`, `etalon render`, `etalon compare`, `etalon approve`, `etalon board`, `etalon variety`, `etalon base-cut`, `etalon trends`, `etalon take`, `etalon animate`, `etalon status`, `etalon show`, `etalon list`, `meaning`, `meaning list`, `meaning show`, `meaning ask`, `meaning new`, `meaning draft`, `meaning truth`, `meaning hot`, `meaning check`, `meaning table`, `meaning approve`, `meaning defects`, `meaning cases`, `meaning case-add`, `meaning decide`, `meaning answers`, `meaning prompt`, `hero-stage`, `import-external`, `prompt`, `prompt export`, `cadence`, `cadence status`, `fal`, `fal models`, `fal plan`, `fal status`, `fal submit`, `cfg`, `cfg sweep`, `surface`, `surface list`, `surface hooks`, `surface interview`, `surface plan`, `surface draft`, `surface approve`, `surface review`, `surface next`, `surface freeze`, `diagnostic`, `diagnostic list`, `diagnostic quiz`, `diagnostic quiz-import`, `diagnostic interview`, `diagnostic plan`, `diagnostic review`, `diagnostic render`, `diagnostic album`, `diagnostic verdict`, `diagnostic export`, `comparison`, `comparison list`, `comparison freeze`, `comparison interview`, `comparison plan`, `comparison draft`, `comparison approve`, `comparison review`, `comparison render`, `comparison qa`, `comparison blind`, `comparison critic`, `comparison album`, `lesson-hypothesis`, `lesson-hypothesis plan`, `lesson-hypothesis report`, `edit`, `edit plan`, `edit run`, `edit composite`, `edit qa`, `edit verdict`, `edit export`, `edit copy-draft`, `edit copy-approve`, `edit asset-review`, `wall-text`, `wall-text interview`, `wall-text brief`, `wall-text draft`, `wall-text review`, `wall-text approve`, `wall-text list`, `wall-text pack`, `wall-text render`, `wall-text qa`, `wall-text album`, `wall-text verdict`, `wall-text export`, `wall-text broll`, `wall-text broll add`, `wall-text broll list`, `wall-text broll inspect`, `wall-text broll verify`, `explainer`, `explainer capabilities`, `explainer new`, `explainer make`, `explainer qa`, `explainer status`, `explainer export`, `explainer preview`, `explainer verdict`, `catalog`, `catalog list`, `catalog route`, `catalog show`, `catalog samples`, `reference`, `reference find`, `reference take`, `reference image`, `reference video`, `reference show`, `reference list`, `reference prompt`, `reference slots`, `reference template`, `reference plan`, `reference adapt`, `reference review`, `reference check`, `reference compare`, `reference variety`, `reference library`, `reference library sync`, `reference library index-runneth`, `reference formats`, `reference format`, `reference spread`, `reference capabilities`, `matrix`, `matrix samples`, `matrix draw`, `matrix meaning`, `matrix trends`, `matrix adheart-top`, `matrix adapt`, `matrix adapt-set`, `matrix adapt-page`, `matrix adapt-bases`, `matrix adheart-search`, `matrix chain-check`, `matrix critic`, `matrix critic-blind`, `matrix card-new`, `matrix card-set`, `matrix card-advance`, `matrix card-back`, `matrix card-show`, `matrix card-board`, `matrix list`, `matrix refs`, `matrix plan`, `matrix formats`, `matrix format`, `matrix concepts`, `matrix coverage`, `matrix multiply`, `infographic`, `infographic refs`, `infographic ideas`, `infographic show`, `infographic brief`, `infographic import`, `infographic plan`, `infographic render`, `infographic album`, `infographic verdict`, `callout`, `callout structures`, `callout candidates`, `callout variants`, `callout drafts`, `callout show`, `callout plan`, `callout render`, `callout album`, `callout verdict`, `longread`, `longread rules`, `longread posts`, `longread approve`, `longread preview`

### `factory.py refs`

Подкоманды: `refs add`, `refs list`, `refs show`, `refs set-roles`, `refs verify`, `refs import-lessons`

Без аргументов.

### `factory.py refs add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | local image path |
| `--roles` | строка | да |  |  | ordered layout,style,identity; identity declares a person is pictured |
| `--source` | строка | да |  |  | image origin |
| `--note` | строка |  |  |  | human reference note |

### `factory.py refs list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py refs show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | registered reference ID, e.g. R001 |

### `factory.py refs set-roles`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | reference ID |
| `<roles>` | строка | да |  |  | comma-separated layout,style,identity; identity requires a human decision |

### `factory.py refs verify`

Без аргументов.

### `factory.py refs import-lessons`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--dry` | флаг |  |  |  | list lesson examples without writing |

### `factory.py lessons`

Подкоманды: `lessons coverage`, `lessons gaps`, `lessons show`

Без аргументов.

### `factory.py lessons coverage`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | structured report |
| `--lesson` | строка |  |  |  | 0–7, KL, SD or CALL |
| `--variety` | флаг |  |  |  | execution dimensions versus lessons; weighted score unchanged |

### `factory.py lessons gaps`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | structured report |

### `factory.py lessons show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | lesson item ID, e.g. L1.13 |

### `factory.py compose`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--from` | строка | да |  |  | approved textless creative ID |
| `--hooks` | целое | да |  |  | number of approved bank hooks (each gets two typography variants) |

### `factory.py critic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py formats`

Подкоманды: `formats list`, `formats tried`, `formats untried`, `formats next`, `formats inspire`, `formats draft`, `formats approve`, `formats plates`, `formats render`

Без аргументов.

### `factory.py formats list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py formats tried`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py formats untried`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py formats next`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--n` | целое |  | `10` |  | recommendation slots, 70 percent own concepts |

### `factory.py formats inspire`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--ad` | строка | да |  |  | local corpus ad ID |

### `factory.py formats draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--from-ad` | строка | да |  |  | local corpus ad ID |

### `factory.py formats approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | draft format ID |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--reason` | строка | да |  |  | human layout review evidence |

### `factory.py formats plates`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | static format batch |

### `factory.py formats render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | static format batch |
| `--plates` | строка |  |  |  | generated textless plate batch; sources must be human approved |

### `factory.py grids`

Подкоманды: `grids draft`, `grids approve`, `grids check-set`

Без аргументов.

### `factory.py grids draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | draft registry directory |
| `--angle` | строка | да |  |  | product angle ID |
| `--n` | целое |  | `6` |  | six frameworks required |

### `factory.py grids approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | draft registry directory |
| `<id>` | строка | да |  |  | draft grid ID |
| `--evidence` | строка | да |  |  | exact approval words of Max |

### `factory.py grids check-set`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | draft registry directory |
| `--file` | строка |  |  |  | local JSON containing grids; defaults to library |

### `factory.py plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--disclosure` | строка |  |  | `omit`, `allow` | allow explicitly restores template disclosure; default omit |
| `--ref` | список |  |  |  | R001[:layout\|style\|identity]; repeat up to 3 images |
| `--grid-style-ref` | строка |  |  |  | explicit grid reference image, e.g. G01 or G02 |
| `--prompt-rev` | целое |  |  | `1`, `2`, `3` | prompt revision; explore 3, ordinary plans 2, follow-ups inherit |
| `--explore` | флаг |  |  |  | visual reconnaissance: exactly N PNG, balanced profiles, ChatGPT only |
| `--profiles` | строка |  |  |  | explore: comma-separated visual profile IDs |
| `--seed` | целое |  |  |  | explore deterministic tie-break seed |
| `--no-refs` | флаг |  |  |  | explore: controlled composition for every profile |
| `--method` | строка |  | `direct` | `direct`, `compose` | explore: complete ad or textless hero for compose |
| `--model-route` | строка |  |  | `auto` | show model advice and cost requirements; never auto-spend |
| `--model-task` | строка |  |  | `text_heavy`, `prompt_adherence`, `prompt_test`, `alternative_render`, `native`, `illustration`, `angles`, `edit` | explicit task for --model-route auto; recommendation only |
| `--text-layout` | строка |  |  |  | explore: override the profile layout default with a static text layout |
| `--typography` | строка |  |  |  | explore: override the profile font default, including brand=on |
| `--with-grids` | флаг |  |  |  | explore: approved grids only, at most 20 percent |
| `--lighting` | строка |  |  | `soft window light`, `soft studio light`, `natural daylight`, `low-key practical light` | explore: choose profile lighting |
| `--camera` | строка |  |  | `smartphone`, `DSLR`, `film` | explore: choose profile camera |
| `--angle` | строка |  |  |  | angle ID from presets |
| `--format` | строка |  |  |  | format ID from presets |
| `--persona` | строка |  |  |  | persona ID from presets |
| `--style` | строка |  |  |  | style ID from presets |
| `--hook` | строка |  |  |  | hook text from the bank |
| `--hook-id` | строка |  |  |  | a bank hook by id (see `hooks rank`) |
| `--ratios` | строка |  | `1:1,9:16,4:5` |  | comma-separated aspect ratios |
| `--variants` | целое |  | `1` |  | re-rolls of the same prompt per (combo, ratio) |
| `--spread` | флаг |  |  |  | fill exactly --n items across angles × formats (filters: --angle, --format) |
| `--n` | целое |  | `12` |  | spread only: exact number of items |
| `--model` | строка |  |  | `default`, `alt`, `grid`, `chatgpt` | static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2 |
| `--allow-risky` | флаг |  |  |  | keep flagged copy only with explicit user consent |
| `--include-losers` | флаг |  |  |  | include disabled hooks only with explicit user consent |
| `--prefix` | строка |  | `AIF` |  | creative ID prefix |
| `--max-credits` | целое |  |  |  | explicit credit cap for this batch (default: presets/models.json max_credits_per_batch) |
| `--awareness` | строка |  |  | `UA`, `PA`, `SA`, `PrA`, `MA` | dossier awareness level: only hooks tagged for it, copy and CTA matched to it |
| `--concept` | строка |  |  |  | source concept ID |
| `--concepts` | строка |  |  |  | comma-separated concept ids; --n per concept, one batch |
| `--from-file` | строка |  |  |  | JSON list of {concept,vary,n,change,ratios}; one batch |
| `--vary` | строка |  |  | `hook`, `persona`, `style`, `scene`, `emotion`, `format`, `ratio`, `archetype`, `text_density`, `text_side`, `framing`, `vibe`, `brand`, `formula`, `model`, `text_layout`, `typography`, `render_style` | axis to vary independently |
| `--change` | список |  |  |  | axis=value base overrides; repeat or pass several |

### `factory.py pack`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--disclosure` | строка |  |  | `omit`, `allow` | allow explicitly restores template disclosure; default omit |
| `--ref` | список |  |  |  | R001[:layout\|style\|identity]; repeat up to 3 images |
| `--grid-style-ref` | строка |  |  |  | explicit grid reference image, e.g. G01 or G02 |
| `--prompt-rev` | целое |  |  | `1`, `2`, `3` | prompt revision; explore 3, ordinary plans 2, follow-ups inherit |
| `--mode` | строка |  | `test` | `test`, `showcase` | test: one execution axis; showcase: pairwise distance >=3 and an untried format |
| `<action>` | строка |  |  | `options`, `like` | operation to perform |
| `<id>` | строка |  |  |  | concept or creative ID for the selected operation |
| `--batch` | строка |  |  |  | source batch directory for pack like |
| `--concept` | строка |  |  |  | source concept ID |
| `--size` | целое |  | `4` |  | pack slots including the base (recommended 3-4) |
| `--vary` | строка |  |  | `hook`, `persona`, `style`, `scene`, `emotion`, `format`, `ratio`, `archetype`, `text_density`, `text_side`, `framing`, `vibe`, `brand`, `formula`, `model`, `text_layout`, `typography`, `render_style` | axis to vary independently |
| `--mix` | строка |  |  |  | comma-separated axes, one per variation |
| `--change` | список |  |  |  | axis=value base overrides; repeat or pass several |
| `--model` | строка |  |  | `default`, `alt`, `grid`, `chatgpt` | static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2 |
| `--ratios` | строка |  |  |  | comma-separated ratios; default 1:1, or parent ratio for like |
| `--max-credits` | целое |  |  |  | explicit planning cap; increase only after explicit user consent |
| `--json` | флаг |  |  |  | print structured JSON |
| `--rebase` | флаг |  |  |  | plan a new paid base instead of reusing; generation needs separate consent |
| `--axis` | строка |  |  | `hook`, `persona`, `style`, `scene`, `emotion`, `format`, `ratio`, `archetype`, `text_density`, `text_side`, `framing`, `vibe`, `brand`, `formula`, `model`, `text_layout`, `typography`, `render_style` | filter the options menu to this axis |
| `--all` | флаг |  |  |  | show all alternatives instead of top five |

### `factory.py gen`

Generate this batch: spends credits only after explicit user consent.

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--confirm-credits` | целое |  |  |  | credit amount approved for this batch; gen spends credits only after explicit user consent |
| `--confirm-images` | целое |  |  |  | number of ChatGPT images authorized for this send; quota gate, no Higgsfield credits |
| `--meaning` | строка |  |  |  | карточка смысла со ссылками на досье (factory.py meaning check); без неё новая партия не отправляется |
| `--no-meaning` | строка |  |  |  | осознанный обход проверки смысла: причина пишется в meaning.json партии |
| `--geo` | строка |  |  |  | страна аудитории, например US или AU,CA,GB: обещание удаления только для US |
| `--parallel` | целое |  | `1` | `1`, `2`, `3`, `4` | сколько картинок ChatGPT запускать одновременно (1–4); по умолчанию 1, студия отправляет пак целиком (до 4) |
| `--timeout` | число |  | `600` |  | maximum wait in seconds |
| `--interval` | число |  | `5` |  | seconds between status polls |

### `factory.py album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--page` | целое |  |  |  | stable album page, starting at 1; only after generation ends |
| `--per-page` | целое |  | `10` |  | images per page, 1–10 |
| `--batch` | строка | да |  |  | batch directory |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--id` | строка |  |  |  | single creative ID |
| `--ids` | строка |  |  |  | comma-separated creative IDs; atomic group verdict |
| `--v` | строка | да |  | `approve`, `reject`, `rework` | human verdict to record |
| `--reason` | строка |  |  |  | human verdict reason |
| `--reviewer` | строка |  | `max` |  | human reviewer name |
| `--more` | строка |  |  |  | rework follow-up axis=value controls; prints a free pack like command |

### `factory.py bind-legacy`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory containing historical PNGs |
| `--dry` | флаг |  |  |  | report eligible bindings without changing registry |

### `factory.py dupes`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--against-registry` | целое |  | `200` |  | maximum historical images to compare, 0 disables |
| `--json` | флаг |  |  |  | print diagnostic visual_warnings |

### `factory.py iterate`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--disclosure` | строка |  |  | `omit`, `allow` | allow explicitly restores template disclosure; default omit |
| `--ref` | список |  |  |  | R001[:layout\|style\|identity]; repeat up to 3 images |
| `--grid-style-ref` | строка |  |  |  | explicit grid reference image, e.g. G01 or G02 |
| `--prompt-rev` | целое |  |  | `1`, `2`, `3` | prompt revision; explore 3, ordinary plans 2, follow-ups inherit |
| `--from` | строка |  |  |  | parent creative ID |
| `--vary-person` | строка |  |  |  | approved PNG: layout/style preserved, new hero, at most two edits |
| `--n` | целое |  | `4` |  | number of planned variants or items |
| `--vary` | строка |  |  | `hook`, `persona`, `style`, `scene`, `emotion`, `format`, `ratio`, `archetype`, `text_density`, `text_side`, `framing`, `vibe`, `brand`, `formula`, `model`, `text_layout`, `typography`, `render_style` | axis to vary independently |
| `--change` | список |  |  |  | axis=value base overrides; repeat or pass several |
| `--ratios` | строка |  | `1:1,9:16,4:5` |  | comma-separated aspect ratios |
| `--max-credits` | целое |  |  |  | explicit planning cap; increase only after explicit user consent |
| `--model` | строка |  |  | `default`, `alt`, `grid`, `chatgpt` | static profile; omitted uses static_default=chatgpt |

### `factory.py concepts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<action>` | строка | да |  | `list`, `show`, `check`, `audit` | operation to perform |
| `<id>` | строка |  |  |  | concept or creative ID for the selected operation |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py textcheck`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--force` | флаг |  |  |  | repeat the local text check |

### `factory.py redo`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--ref` | список |  |  |  | R001[:layout\|style\|identity]; repeat up to 3 images |
| `--grid-style-ref` | строка |  |  |  | explicit grid reference image, e.g. G01 or G02 |
| `--prompt-rev` | целое |  |  | `1`, `2`, `3` | prompt revision; explore 3, ordinary plans 2, follow-ups inherit |
| `--batch` | строка | да |  |  | batch directory |
| `--model` | строка |  |  | `default`, `alt`, `grid`, `chatgpt` | static profile: omitted uses chatgpt; default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2 |
| `--ids` | список |  |  |  | creative IDs to include |
| `--max-credits` | целое |  |  |  | explicit planning cap; increase only after explicit user consent |

### `factory.py show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py ingest`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--results` | строка |  |  |  | local results JSON to ingest |
| `--no-download` | флаг |  |  |  | use local files without downloading |

### `factory.py gallery`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py csv`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py verdicts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--file` | строка |  |  |  | verdicts.json exported from the gallery (default: <batch>/verdicts.json) |

### `factory.py jobs`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--merge-file` | строка |  |  |  | raw JSON output of generate_image_batch or jobs_wait |
| `--attempt` | строка |  |  |  | comma-separated indexes about to be submitted (register BEFORE calling the service) |
| `--release` | строка |  |  |  | comma-separated indexes with unknown outcome that a human verified have NO job in Higgsfield |
| `--note` | строка |  |  |  | with --release: what was checked |
| `--for-attempt` | строка |  |  |  | with --merge-file: the attempt id printed by --attempt that this response answers (required for submission responses) |
| `--resolve` | строка |  |  |  | a BLOCKED index (conflicting sources): record which job is real, with --job and --note |
| `--job` | строка |  |  |  | with --resolve: the job id that a human verified in Higgsfield |

### `factory.py status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py results`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py credits`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--transactions` | строка | да |  |  | raw JSON output of the Higgsfield `transactions` tool |

### `factory.py export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--all-verified` | флаг |  |  |  | export every completed, verified, flag-free file (default: only ready = approved) |
| `--zip` | флаг |  |  |  | also write <batch_id>.zip next to the batch |

### `factory.py presets`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--html` | флаг |  |  |  | write a local presets HTML page |

### `factory.py lint`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py hooks`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<action>` | строка | да |  | `rank`, `refresh`, `draft`, `approve` | operation to perform |
| `--angle` | строка |  |  |  | angle ID from presets |
| `--awareness` | строка |  |  | `UA`, `PA`, `SA`, `PrA`, `MA` | awareness level used to filter hooks |
| `<id>` | строка |  |  |  | draft hook ID for human approval |
| `--text` | строка |  |  |  | English draft hook text; approve: require this exact reviewed text (refuse if changed) |
| `--source` | строка |  |  |  | source bet ID for a draft |
| `--by` | строка |  |  | `max` | human approval, only after explicit words of Max |
| `--evidence` | строка |  |  |  | Max’s own words approving this exact draft text |
| `--format` | строка |  |  |  | format ID from presets |
| `--include-losers` | флаг |  |  |  | include disabled hooks only with explicit user consent |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py capabilities`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py anim`

Подкоманды: `anim pack`, `anim render`, `anim still`, `anim qa`, `anim album`, `anim verdict`, `anim export`, `anim music`, `anim art`, `anim capabilities`

Без аргументов.

### `factory.py anim pack`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--disclosure` | строка |  |  | `omit`, `allow` | allow explicitly restores template disclosure; default omit |
| `--concept` | строка | да |  |  | source concept ID |
| `--template` | строка |  | `A03` | `A03`, `A01`, `A02`, `A13`, `A04`, `A06`, `A05`, `A10`, `A14`, `A15`, `A16`, `A17`, `auto`, `L0` | render template ID |
| `--ratio` | строка |  | `9:16` | `9:16`, `4:5`, `1:1` | output aspect ratio |
| `--vary` | строка |  | `motion` |  | axes: music, motion, font_profile, color_profile, template, hook, art, layout_variant, style_profile, timing_profile, duration_s; base + independent variants |
| `--size` | целое |  | `4` |  | pack slots including the base (recommended 3-4) |
| `--mode` | строка |  | `test` | `test`, `showcase` | test for one-factor variants, showcase for combined executions |
| `--dry` | флаг |  |  |  | check and plan without committing a batch |
| `--matrix` | флаг |  |  |  | print supported template and ratio combinations |
| `--source` | строка |  |  |  | approved static ID for L0 |
| `--track` | строка |  | `mixkit_1210` |  | registered music track ID |
| `--out` | строка |  | `factory/out-anim` |  | output root for planned batches and local artifacts |
| `--state` | строка |  |  |  | shared factory state for creative numbering (default: factory/state, independent of --out) |
| `--layout-variant` | строка |  |  |  | layout supported by the template |
| `--art` | строка |  |  |  | registered base art ID; no ingest or fallback |
| `--style-profile` | строка |  | `light` | `light`, `ink-dark`, `accent`, `photo-dark` | registered visual style profile |
| `--timing-profile` | строка |  | `overview` | `overview`, `hook_intro`, `slow20`, `paced15` | registered timing profile |
| `--duration-s` | целое |  | `15` | `15`, `20` | duration in seconds |
| `--seed` | целое |  |  |  | auto-template rotation; default next batch number |
| `--motion` | строка |  | `breathe` | `breathe`, `push`, `drift`, `none`, `pop`, `slide` | background motion preset |

### `factory.py anim render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |
| `--only` | список |  |  |  | render only these creative IDs |
| `--jobs` | целое |  | `1` |  | parallel local render workers |

### `factory.py anim still`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |
| `--only` | список |  |  |  | render only these creative IDs |

### `factory.py anim qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |

### `factory.py anim album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |

### `factory.py anim verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |
| `--still` | флаг |  |  |  | bind the human verdict to the settled PNG hash |
| `--id` | строка | да |  |  | creative ID |
| `--v` | строка | да |  | `approve`, `reject`, `rework` | human verdict to record |
| `--reviewer` | строка |  | `max` |  | human reviewer name |
| `--reason` | строка |  |  |  | human verdict reason |

### `factory.py anim export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch directory |
| `--prototype` | флаг |  |  |  | export marked prototype files only on explicit request |
| `--stills` | флаг |  |  |  | export human-approved PNGs with four QA PASS; no music gate |

### `factory.py anim music`

Подкоманды: `anim music list`, `anim music import`, `anim music inspect`, `anim music approve`, `anim music block`, `anim music audit`

Без аргументов.

### `factory.py anim music list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--approved` | флаг |  |  |  | list only approved music |
| `--platform` | строка |  | `meta` |  | target advertising platform |

### `factory.py anim music import`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--file` | строка | да |  |  | local asset metadata: file |
| `--license-file` | строка | да |  |  | local asset metadata: license-file |
| `--track-id` | строка | да |  |  | local asset metadata: track-id |
| `--title` | строка | да |  |  | local asset metadata: title |
| `--artist` | строка | да |  |  | local asset metadata: artist |
| `--source` | строка | да |  |  | local asset metadata: source |
| `--source-url` | строка | да |  |  | local asset metadata: source-url |
| `--license-name` | строка | да |  |  | local asset metadata: license-name |
| `--license-version` | строка | да |  |  | local asset metadata: license-version |
| `--paid-ads-allowed` | флаг |  |  |  | license evidence permits paid advertising |
| `--platforms` | строка |  |  |  | comma-separated licensed platforms |
| `--attribution` | строка |  |  |  | required attribution text |
| `--content-id-note` | строка |  |  |  | Content ID rights evidence |

### `factory.py anim music inspect`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--track` | строка | да |  |  | registered music track ID |

### `factory.py anim music approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--track` | строка | да |  |  | registered music track ID |
| `--by` | строка | да |  |  | human granting license approval |
| `--note` | строка | да |  |  | evidence or explanation for this operation |

### `factory.py anim music block`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--track` | строка | да |  |  | registered music track ID |

### `factory.py anim music audit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка |  |  |  | batch directory |

### `factory.py anim art`

Подкоманды: `anim art list`, `anim art inspect`, `anim art verify`, `anim art add`

Без аргументов.

### `factory.py anim art list`

Без аргументов.

### `factory.py anim art inspect`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--art` | строка | да |  |  | registered art ID |

### `factory.py anim art verify`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--art` | строка |  |  |  | omit to OCR and verify every registered art |

### `factory.py anim art add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--file` | строка | да |  |  | local asset metadata: file |
| `--kind` | строка | да |  |  | local asset metadata: kind |
| `--ratio` | строка | да |  |  | local asset metadata: ratio |
| `--roi` | строка | да |  |  | local asset metadata: roi |
| `--art-id` | строка | да |  |  | local asset metadata: art-id |
| `--scene` | строка | да |  |  | local asset metadata: scene |
| `--families` | строка | да |  |  | local asset metadata: families |
| `--provenance` | строка | да |  |  | local asset metadata: provenance |
| `--visual-by` | строка | да |  |  | local asset metadata: visual-by |
| `--visual-note` | строка | да |  |  | local asset metadata: visual-note |
| `--visual-checked` | флаг | да |  |  | explicit human confirmation of visual review |
| `--persona-id` | строка |  |  |  | registered persona ID |
| `--casting-label` | строка |  |  |  | human casting label |
| `--text-review` | строка |  |  |  | explicit reviewed_false_positive evidence JSON; never from visual flags |

### `factory.py anim capabilities`

Без аргументов.

### `factory.py learn`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root (unused; accepted for symmetry) |
| `--state` | строка |  | `factory/state` |  | state root; snapshots live in <state>/learn/ |
| `<action>` | строка | да |  | `sync`, `report`, `next`, `show` | sync = read PostHog/admin/competitors; report/next/show = offline |
| `<id>` | строка |  |  |  | show: concept id (PP_036, GW8a, AIF_039_v9) or an ad/file name |
| `--json` | флаг |  |  |  | print structured JSON |
| `--dim` | строка |  |  |  | report: comma-separated slices (quiz,angle,pain,hook_type,exec_format,style,emotion,persona,has_face,text_density,offer,cta_type,media_type) |
| `--top` | целое |  |  |  | report: how many concepts to list |
| `--n` | целое |  | `10` |  | next: directions to propose (split 70/30) |

### `factory.py dossier`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root (unused; accepted for symmetry) |
| `--state` | строка |  | `factory/state` |  | state root (unused; accepted for symmetry) |
| `<action>` | строка | да |  | `angles`, `angle`, `personas`, `themes`, `promises`, `refs` | what to show |
| `<id>` | строка |  |  |  | angle: dossier angle id, e.g. A3 |
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py studio`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | factory batches root (static samples/packs are planned here) |
| `--state` | строка |  | `factory/state` |  | registry and learn snapshots |
| `--orders` | строка |  | `factory/out-studio` |  | studio orders root |
| `--vif-out` | строка |  | `factory/out-vif` |  | video plans root (vif.py) |
| `--vif-state` | строка |  | `factory/state-vif` |  | video state root (vif.py) |
| `<action>` | строка | да |  | `menu`, `new`, `next`, `options`, `set`, `card`, `approve`, `go`, `attach`, `preview`, `review`, `list`, `quiz` | menu/list read; new/set/approve/review write the order; go plans the executor batch (never spends) |
| `<pairs>` | список | да |  |  | set: key=value pairs |
| `--order` | строка |  |  |  | order id STU-YYYYMMDD-NNN |
| `--media` | строка |  |  | `static`, `animated`, `video` | new: static \| animated \| video |
| `--mode` | строка |  |  | `explore`, `showcase`, `test` | new static/animated defaults to showcase; test preserves the legacy one-axis flow |
| `--images` | целое |  |  |  | approve --pack in explore: exact remaining PNG count |
| `--basis` | строка |  |  |  | new: own:PP_036 \| concept:C01 |
| `--set` | список |  |  |  | new/set: key=value answer said by Max (repeat; authored pack_values=comma-separated exact persona or bank-hook IDs including sample; kept until checked) |
| `--quick` | флаг |  |  |  | new: fill every question with the recommendation (a proposal, not an approval) and show the card |
| `--like` | строка |  |  |  | new: start from another order's answers (as proposals) |
| `--key` | строка |  |  |  | options: which question |
| `--card` | флаг |  |  |  | approve: the current card version |
| `--pack` | флаг |  |  |  | approve/go: the pack |
| `--sample` | флаг |  |  |  | go: plan the sample with its executor (no spending; once per order) |
| `--render` | флаг |  |  |  | go: local Tixu zoom render of the approved image(s) (0 credits) |
| `--credits` | число |  |  |  | approve --pack: the credits Max agreed for the pack (finite, >= the pack price) |
| `--evidence` | строка |  |  |  | approve/review: Max's own words |
| `--expect-version` | целое |  |  |  | approve/review: viewed order version; checked under the order lock |
| `--expect-card-sha256` | строка |  |  |  | approve --card/--pack: viewed card_sha256; checked atomically with consent |
| `--expect-file` | список |  |  |  | review: viewed file path; repeat in preview order for explore |
| `--expect-sha` | строка |  |  |  | review: viewed preview.sha256; checked atomically with the verdict |
| `--file` | строка |  |  |  | attach: the ChatGPT image, or the final mp4 of a video sample |
| `--variant` | строка |  |  |  | attach: the pack item the image is for |
| `--stage` | строка |  |  | `image`, `video` | preview/review: image before zoom, or (default) sample file itself |
| `--v` | строка |  |  | `approve`, `rework`, `reject` | review: Max's verdict |
| `--note` | строка |  |  |  | review: optional note |
| `--json` | флаг |  |  |  | print structured JSON (for Hermes) |
| `--telegram` | флаг |  |  |  | card: plain-Russian message for Max in Telegram (forward verbatim) |

### `factory.py personas`

Подкоманды: `personas add`

Без аргументов.

### `factory.py personas add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | unique lowercase character ID |
| `--label` | строка | да |  |  | Russian character label |
| `--look` | строка | да |  |  | English appearance, adult, no personal or celebrity names |
| `--from-ref` | строка |  |  |  | reference with human-authorized identity role |
| `--dossier` | строка |  |  | `P1`, `P2`, `P3`, `P4` | optional dossier persona hypothesis |

### `factory.py cp`

Подкоманды: `cp library`, `cp context`, `cp week`, `cp produce`, `cp critic`, `cp gallery`, `cp close`

Без аргументов.

### `factory.py cp library`

Подкоманды: `cp library import-competitors`, `cp library sync-own`, `cp library sync-competitors`, `cp library list`

Без аргументов.

### `factory.py cp library import-competitors`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--dir` | строка |  | `C:\Users\Max\ai-stack\nexpanse\outputs\competitor-static-refs-2026-10-04` |  | read-only source directory |
| `--state` | строка |  | `factory/state` |  | factory state directory |

### `factory.py cp library sync-own`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--min-purchases` | целое |  | `2` |  | minimum Meta purchases per file |
| `--top` | целое |  | `30` |  | maximum files, ranked by spend among eligible files |
| `--state` | строка |  | `factory/state` |  | factory state directory |

### `factory.py cp library sync-competitors`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--days` | целое |  | `30` |  | maximum age of monitor snapshot in days |
| `--state` | строка |  | `factory/state` |  | factory state directory |

### `factory.py cp library list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--own` | флаг |  |  |  | only own sources |
| `--competitor` | флаг |  |  |  | only competitor sources |
| `--json` | флаг |  |  |  | structured JSON |
| `--state` | строка |  | `factory/state` |  | factory state directory |

### `factory.py cp context`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--json` | флаг |  |  |  | structured context JSON (<=40 KB) |

### `factory.py cp week`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--n` | целое |  | `5` |  | requested number of bets |
| `--dry` | флаг |  |  |  | call strategist and validate without saving bets or drafts |

### `factory.py cp produce`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--week` | строка |  |  |  | ISO week YYYY-Www (default current week) |
| `--bet` | строка |  |  |  | one saved bet ID |
| `--all` | флаг |  |  |  | all executable bets in this week |
| `--limit` | целое |  |  |  | maximum NEW images per bet this call (e.g. 1 for rehearsal) |
| `--meaning` | строка |  |  |  | карточка смысла со ссылками на досье для этих ставок (factory.py meaning check) |
| `--no-meaning` | строка |  |  |  | осознанный обход проверки смысла: причина пишется в meaning.json партии |
| `--geo` | строка |  |  |  | страна аудитории, например US или AU,CA,GB: обещание удаления только для US |

### `factory.py cp critic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--batch` | строка | да |  |  | batch directory with generated images |

### `factory.py cp gallery`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--week` | строка |  |  |  | ISO week YYYY-Www (default current week) |

### `factory.py cp close`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  | `factory/state` |  | factory state directory |
| `--out` | строка |  | `factory/out` |  | static batch output directory |
| `--week` | строка |  |  |  | ISO week YYYY-Www (default current week) |

### `factory.py zoom`

Подкоманды: `zoom batch`, `zoom subtle`, `zoom verdict`, `zoom export`

Без аргументов.

### `factory.py zoom batch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--ids` | строка | да |  |  | comma-separated approved source IDs |
| `--profile` | строка |  | `push` | `push`, `pull_out`, `pan`, `tour`, `punch_in` | local motion profile |
| `--duration` | целое |  | `6` |  | seconds |
| `--music` | строка |  |  |  | full export_gate music record; default none |

### `factory.py zoom subtle`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--request-review` | строка |  |  |  | human review JSON for exact request-preview.json payload, media SHA and roles |
| `--from` | строка | да |  |  | approved source ID |
| `--source-out` | строка |  | `factory/out` |  | static output root |
| `--source-state` | строка |  | `factory/state` |  | static state root |
| `--duration` | целое |  | `4` |  | 3..5 seconds |
| `--model` | строка |  | `kling3_0_turbo` | `kling3_0_turbo`, `seedance_2_0` | explicit paid model |

### `factory.py zoom verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--manifest` | строка | да |  |  | local-manifest.json |
| `--id` | строка | да |  |  | video ID |
| `--value` | строка | да |  | `approve`, `reject` | human verdict |
| `--evidence` | строка | да |  |  | review of entire motion and text |

### `factory.py zoom export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--manifest` | строка | да |  |  | local-manifest.json |
| `--dest` | строка | да |  |  | local destination folder |

### `factory.py research`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<action>` | строка | да |  | `context`, `objections`, `journey`, `quality` | research view or advisory content evaluation |
| `--file` | строка |  |  |  | quality evaluation JSON |
| `--state` | строка |  | `factory/state` |  | critic runtime state |

### `factory.py console`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--port` | целое |  | `8765` |  | loopback HTTP port; 0 or an occupied port chooses an available port |
| `--no-browser` | флаг |  |  |  | print the one-time URL without opening a browser |

### `factory.py lesson-workflow`

Подкоманды: `lesson-workflow short-bank`, `lesson-workflow short-plan`, `lesson-workflow experiment`, `lesson-workflow advance`, `lesson-workflow video-experiment`, `lesson-workflow video-collect`

Без аргументов.

### `factory.py lesson-workflow short-bank`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py lesson-workflow short-plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py lesson-workflow experiment`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py lesson-workflow advance`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py lesson-workflow video-experiment`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py lesson-workflow video-collect`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local workflow JSON |
| `--save` | строка |  |  |  | local result JSON |

### `factory.py voice-design`

Подкоманды: `voice-design plan`, `voice-design room`

Без аргументов.

### `factory.py voice-design plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | voice specification JSON |

### `factory.py voice-design room`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--source` | строка | да |  |  | local speech audio |
| `--dest` | строка | да |  |  | new WAV path |
| `--room` | строка | да |  | `small_room`, `kitchen`, `car`, `phone_call` | fixed acoustic profile |
| `--denoise` | флаг |  |  |  | local highpass and denoise before room effect; not emotional Enhance |

### `factory.py style-preset`

Подкоманды: `style-preset list`, `style-preset plan`, `style-preset submit`, `style-preset merge`, `style-preset fetch`, `style-preset review`, `style-preset status`, `style-preset image-list`, `style-preset image-plan`

Без аргументов.

### `factory.py style-preset list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py style-preset plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | preset ID, execute_preset route, config and approved fetched video source JSON |

### `factory.py style-preset submit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--plan` | строка | да |  |  | PRESET-… directory written by style-preset plan |
| `--confirm-credits` | строка | да |  |  | exact quoted credits; spends credits only after explicit user consent |
| `--evidence` | строка | да |  |  | the words of the human who approved this amount |

### `factory.py style-preset merge`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--plan` | строка | да |  |  | PRESET-… directory written by style-preset plan |
| `--file` | строка | да |  |  | raw MCP response JSON (execute_preset job_ids or jobs_wait jobs) |
| `--for-attempt` | строка |  |  |  | attempt id printed by submit; required for the submission response |

### `factory.py style-preset fetch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--plan` | строка | да |  |  | PRESET-… directory written by style-preset plan |

### `factory.py style-preset review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--plan` | строка | да |  |  | PRESET-… directory written by style-preset plan |
| `--verdict` | строка | да |  |  | approve or reject |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--evidence` | строка | да |  |  | what the human saw and decided |

### `factory.py style-preset status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--plan` | строка | да |  |  | PRESET-… directory written by style-preset plan |

### `factory.py style-preset image-list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py style-preset image-plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | JSON: style (ID or name), persona, angle, ratio 1:1\|9:16, quality |

### `factory.py etalon`

Подкоманды: `etalon new`, `etalon base`, `etalon base-batch`, `etalon base-link`, `etalon base-ref`, `etalon base-scene`, `etalon fill`, `etalon render`, `etalon compare`, `etalon approve`, `etalon board`, `etalon variety`, `etalon base-cut`, `etalon trends`, `etalon take`, `etalon animate`, `etalon status`, `etalon show`, `etalon list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  |  |  | папка состояния (по умолчанию state) |

### `factory.py etalon new`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | идентификатор эталона |
| `--image` | строка | да |  |  | путь к файлу образца |
| `--source` | строка | да |  |  | откуда взят образец |
| `--note` | строка |  |  |  | человеческая заметка |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon base`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--name` | строка | да |  |  | имя основы, например SP |
| `--name2` | список |  |  |  | ещё имя основы с тем же файлом промпта |
| `--file` | строка | да |  |  | файл с промптом |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon base-batch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--batch-id` | строка | да |  |  | вид BS-20261104-01 |
| `--reviewer` | строка | да |  |  | кто утверждает копирайт (обычно max) |
| `--evidence` | строка | да |  |  | основание утверждения |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon base-link`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--batch` | строка | да |  |  | папка партии out/<batch-id> или её id |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon base-ref`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--name` | строка | да |  |  | имя основы, которую связываем |
| `--ref` | строка | да |  |  | имя основы-образца (герой оттуда) |
| `--state` | строка |  |  |  | папка состояния |
| `--role` | строка |  | `style` | `style`, `layout`, `identity` | style для кота и предмета, identity только для человека по решению человека |
| `--reviewer` | строка |  |  |  | для identity: max или human |
| `--evidence` | строка |  |  |  | для identity: слова этого человека |

### `factory.py etalon base-scene`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--direction` | строка | да |  | `SP`, `SC`, `LK`, `DB`, `FS`, `ID` | код направления |
| `--meaning` | строка | да |  |  | карточка смысла с этим направлением |
| `--name` | строка |  |  |  | имя основы (по умолчанию код направления) |
| `--model` | строка |  | `deepseek/deepseek-v4-flash` |  | модель OpenRouter |
| `--max-cost` | число |  | `0.02` |  | лимит расхода, $ |
| `--dry` | флаг |  |  |  | только показать, основу не сохранять |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon fill`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--direction` | строка | да |  | `SP`, `SC`, `LK`, `DB`, `FS`, `ID` | код направления |
| `--meaning` | строка | да |  |  | карточка смысла с этим направлением |
| `--model` | строка |  | `anthropic/claude-sonnet-5.5` |  | модель OpenRouter |
| `--max-cost` | число |  | `0.02` |  | лимит расхода, $ |
| `--dry` | флаг |  |  |  | только показать, copy.json не трогать |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--direction` | строка | да |  | `SP`, `SC`, `LK`, `DB`, `FS`, `ID`, `all` | код направления или all (только после approve) |
| `--dump-dom` | флаг |  |  |  | напечатать результаты замера (<title>) |
| `--meaning` | строка |  |  |  | карточка смысла со ссылками на досье; для --direction all ещё и одобренная человеком |
| `--no-meaning` | строка |  |  |  | обойти разбор смысла: причина, пишется в журнал образца |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon compare`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--direction` | строка | да |  | `SP`, `SC`, `LK`, `DB`, `FS`, `ID` | код направления |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--by` | строка | да |  | `claude`, `max` | кто одобрил: claude или max |
| `--evidence` | строка | да |  |  | слова Max/Claude, не короче 15 символов |
| `--note` | строка |  |  |  | заметка к одобрению |
| `--meaning` | строка |  |  |  | карточка смысла, одобренная человеком |
| `--no-meaning` | строка |  |  |  | обойти разбор смысла: причина, пишется в журнал образца |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon board`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon variety`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon base-cut`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--name` | строка | да |  |  | имя основы |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon trends`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--media` | строка |  | `image` | `image`, `video` | картинки или ролики |
| `--limit` | целое |  | `12` |  | сколько образцов показать |
| `--min-days` | целое |  | `14` |  | держится в показах не меньше стольких дней |
| `--direction` | строка |  |  |  | только это Направление |
| `--niches` | строка |  | `all` | `ours`, `other`, `all` | наша ниша, другие или все |
| `--sheet` | строка |  |  |  | путь к HTML-файлу |
| `--json` | флаг |  |  |  | вывод JSON |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon take`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<row_id>` | строка | да |  |  | id строки в базе |
| `--as` | строка | да |  |  | идентификатор эталона |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon animate`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--direction` | строка | да |  |  | код направления |
| `--evidence` | строка | да |  |  | основание |
| `--by` | строка |  | `claude` | `claude`, `max`, `human` | кто одобрил: claude даёт пробный файл, max или human рабочий |
| `--profile` | строка |  | `push` | `push`, `breathe` | наезд или дыхание |
| `--amount` | целое |  | `4` |  | сила зума в процентах, от 1 до 8 |
| `--seconds` | число |  | `15` |  | длина ролика в секундах |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--json` | флаг |  |  |  | вывод в JSON |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py etalon list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | вывод в JSON |
| `--state` | строка |  |  |  | папка состояния |

### `factory.py meaning`

Подкоманды: `meaning list`, `meaning show`, `meaning ask`, `meaning new`, `meaning draft`, `meaning truth`, `meaning hot`, `meaning check`, `meaning table`, `meaning approve`, `meaning defects`, `meaning cases`, `meaning case-add`, `meaning decide`, `meaning answers`, `meaning prompt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--root` | строка |  |  |  | папка с presets/ (по умолчанию рядом с meaning.py) |

### `factory.py meaning list`

Без аргументов.

### `factory.py meaning show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id карточки |

### `factory.py meaning ask`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id карточки |

### `factory.py meaning new`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id карточки, только a-z 0-9 и подчёркивание |
| `--image` | строка | да |  |  | путь к файлу образца |
| `--text` | строка | да |  |  | текст образца (что читается на картинке) |
| `--title` | строка |  |  |  | краткое название карточки |

### `factory.py meaning draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | имя образца для журнала расходов |
| `--image` | строка | да |  |  | путь к картинке образца |
| `--text` | строка | да |  |  | слова на образце |
| `--model` | строка |  | `anthropic/claude-sonnet-5.5` |  | модель OpenRouter |
| `--max-cost` | число |  | `0.1` |  | лимит расхода на прогон, $ |
| `--geo` | строка |  |  |  | для какой аудитории писать: US, WW (весь мир без США), GB, AU, CA |
| `--repair-rounds` | целое |  | `2` |  | сколько раз модель исправляет свой черновик (0 — ни разу) |
| `--no-repair` | флаг |  |  |  | без самопроверки: модель не исправляет свой черновик по замечаниям проверок |

### `factory.py meaning truth`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id карточки |
| `--model` | строка |  | `deepseek/deepseek-v4-flash` |  | модель OpenRouter |
| `--max-cost` | число |  | `0.05` |  | лимит расхода, $ |

### `factory.py meaning hot`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--direction` | строка |  |  | ``, `SP`, `SC`, `LK`, `DB`, `FS`, `ID` | только это направление |

### `factory.py meaning check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка |  |  |  | id карточки; без него — все карточки |

### `factory.py meaning table`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  |  |  | файл CSV для таблицы (иначе текст в консоль) |

### `factory.py meaning approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id карточки |
| `--by` | строка | да |  |  | кто одобрил |
| `--evidence` | строка | да |  |  | слова человека, основание одобрения |

### `factory.py meaning defects`

Без аргументов.

### `factory.py meaning cases`

Без аргументов.

### `factory.py meaning case-add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | id кейса |
| `--verdict` | строка | да |  | `bad`, `good`, `better`, `ok` | bad, good, better или ok |
| `--who` | строка | да |  |  | кто сказал |
| `--lines` | строка | да |  |  | где это в разборе (страницы/строки) |
| `--ref-image` | строка | да |  |  | путь к образцу |
| `--ref-text` | строка | да |  |  | текст образца |
| `--why` | строка | да |  |  | почему это хорошо или плохо |
| `--defects` | строка | да |  |  | имена ошибок через запятую, из словаря defects |
| `--fix` | строка |  |  |  | как править |
| `--quote` | строка |  |  |  | дословные слова человека |
| `--ours-image` | строка |  |  |  | путь к нашей версии |
| `--ours-text` | строка |  |  |  | текст нашей версии |

### `factory.py meaning decide`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--question` | строка | да |  |  | вопрос, на который отвечает решение |
| `--answer` | строка | да |  |  | ответ словами Max |
| `--rule` | строка | да |  |  | правило для завода |

### `factory.py meaning answers`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--file` | строка | да |  |  | JSON: {doc_id: {verdict, note}} |

### `factory.py meaning prompt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--text` | строка | да |  |  | текст образца (что читается на картинке) |
| `--out` | строка |  |  |  | файл, куда записать промпт (иначе в консоль) |

### `factory.py hero-stage`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | source static plan directory |
| `--index` | целое |  |  |  | source plan item index |
| `--setting` | строка | да |  | `podcast`, `stage`, `interview`, `workspace` | visual set only, no credentials |

### `factory.py import-external`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local PNG generated by a human |
| `--generator` | строка | да |  |  | midjourney, krea, reve or another lowercase generator name |
| `--prompt-file` | строка | да |  |  | factory-exported prompt JSON with copy and provenance |

### `factory.py prompt`

Подкоманды: `prompt export`

Без аргументов.

### `factory.py prompt export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | static plan directory (from plan or concept) |
| `--index` | целое |  |  |  | static plan item index |
| `--target` | строка | да |  |  | generator; midjourney adds --ar and --style raw |
| `--save` | строка | да |  |  | output prompt JSON plus adjacent TXT for the human |

### `factory.py cadence`

Подкоманды: `cadence status`

Без аргументов.

### `factory.py cadence status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--since` | строка |  |  |  | first date YYYY-MM-DD (default current Monday; at most 366 days back) |
| `--at` | строка |  |  |  | audit timestamp with timezone (default current Minsk time) |

### `factory.py fal`

Подкоманды: `fal models`, `fal plan`, `fal status`, `fal submit`

Без аргументов.

### `factory.py fal models`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py fal plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local request JSON with model, prompt, params and exact reviews |

### `factory.py fal status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | fal plan directory |

### `factory.py fal submit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | fal plan directory |
| `--confirm-usd` | строка | да |  |  | exact USD total; only after explicit human consent |
| `--evidence` | строка | да |  |  | human amount approval; live transport is not installed |

### `factory.py cfg`

Подкоманды: `cfg sweep`

Без аргументов.

### `factory.py cfg sweep`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | local Kling request JSON |

### `factory.py surface`

Подкоманды: `surface list`, `surface hooks`, `surface interview`, `surface plan`, `surface draft`, `surface approve`, `surface review`, `surface next`, `surface freeze`

Без аргументов.

### `factory.py surface list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--category` | строка |  |  |  | filter: plain, interfaces, household, city, nature, body, unusual |

### `factory.py surface hooks`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--angle` | строка | да |  |  | dossier angle, e.g. spam_calls |
| `--persona` | строка |  |  |  | persona ID to prefer its hooks |
| `--technique` | строка |  |  |  | curiosity_gap, pain_dream, value_framing, identity_trigger or pattern_disruption |

### `factory.py surface interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | answers JSON: product, audience, message, surfaces, mood, material, ratio, constraints |
| `--save` | строка |  |  |  | write the final plan spec JSON here when the interview is complete |
| `--prompts-only` | флаг |  |  |  | when complete, print only the three final prompts as three paragraphs |

### `factory.py surface plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | plan spec JSON (from the interview); flags below override its fields |
| `--hook` | строка |  |  |  | bank hook ID or exact text, 3–10 words |
| `--surfaces` | строка |  |  |  | comma-separated surface IDs: one sample or three clearly different surfaces |
| `--material` | строка |  |  |  | one material for all surfaces; defaults are per surface |
| `--letterform` | строка |  |  |  | sans, serif, handwritten, marker, stencil or script |
| `--texture` | строка |  |  |  | clean, rough, smudged, wet, grainy or imperfect |
| `--mood` | строка |  |  |  | clean_ugc, editorial_minimal, warm_morning, high_contrast, nostalgic_film or raw_smartphone |
| `--ratio` | строка |  |  |  | 1:1, 4:5 (default), 9:16, 2:3 or 16:9 (16:9: Nano Banana 2 only; overlay route: base three only) |
| `--persona` | строка |  |  |  | persona ID for audience cues |
| `--objects` | строка |  |  |  | for arranged_objects: which unbranded objects form the letters |
| `--constraint` | список |  |  |  | campaign constraint; repeatable |
| `--route` | строка |  |  |  | generated (default) or overlay (textless plate + local text, wave-41 static_formats batch) |
| `--copy` | строка |  |  |  | overlay only: hook (default, the chosen hook alone) or concept (add the concept bank lines) |
| `--model` | строка |  |  |  | chatgpt (default, 0 credits), nano_banana_2 / nano_banana_pro or gpt_image_2 (credits, consent at gen) |

### `factory.py surface draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | surface idea JSON: id, category, setting, text_zone, interaction, materials, camera, people, label_ru, idea |

### `factory.py surface approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | draft surface ID |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--reason` | строка | да |  |  | human review evidence (at least 12 characters) |

### `factory.py surface review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | text_on_surface batch directory |
| `--reviewer` | строка | да |  |  | Max (or another human), never an agent |
| `--evidence` | строка | да |  |  | the words of the human who read the exact prompts (at least 12 characters) |
| `--ids` | строка |  |  |  | comma-separated item IDs; default all items |

### `factory.py surface next`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--n` | целое |  | `3` |  | how many untried surfaces to suggest |

### `factory.py surface freeze`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--print` | флаг |  |  |  | print surfaces_policy.py source for the current catalogue |
| `--check` | флаг |  |  |  | exit 3 when the catalogue scenes drifted from the frozen table |

### `factory.py diagnostic`

Подкоманды: `diagnostic list`, `diagnostic quiz`, `diagnostic quiz-import`, `diagnostic interview`, `diagnostic plan`, `diagnostic review`, `diagnostic render`, `diagnostic album`, `diagnostic verdict`, `diagnostic export`

Без аргументов.

### `factory.py diagnostic list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py diagnostic quiz`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--funnel` | строка |  |  |  | quiz funnel key, e.g. spam-a |

### `factory.py diagnostic quiz-import`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | saved public quiz bundle (JS) — the factory never downloads it |
| `--url` | строка | да |  |  | where the human saved it from |
| `--captured-at` | строка |  |  |  | ISO time of the capture (default now) |
| `--save` | строка |  |  |  | write the parsed candidate snapshot here for review (not into presets) |

### `factory.py diagnostic interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | answers JSON: niche, subniche, audience, problem, parameters, cta, style, constraints, language, placement, _offered |
| `--save` | строка |  |  |  | write the final plan spec JSON here when the interview is complete |
| `--prompt-only` | флаг |  |  |  | when complete, print only the final English prompt |

### `factory.py diagnostic plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan spec JSON (from the interview) |
| `--route` | строка |  |  |  | local (default) or generated |
| `--model` | строка |  |  |  | generated route: chatgpt (default, 0 credits), nano_banana_2 / nano_banana_pro or gpt_image_2 (credits, consent at gen) |
| `--plate` | строка |  |  |  | photo/printed-sheet styles: art_id of an approved text-free plate |

### `factory.py diagnostic review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | diagnostic_preview batch directory |
| `--reviewer` | строка | да |  |  | Max (or another human), never an agent |
| `--evidence` | строка | да |  |  | the words of the human who read the exact prompt (at least 12 characters) |

### `factory.py diagnostic render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | diagnostic_preview batch directory |

### `factory.py diagnostic album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | diagnostic_preview batch directory |

### `factory.py diagnostic verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | diagnostic_preview batch directory |
| `--id` | строка | да |  |  | item ID |
| `--value` | строка | да |  | `approve`, `reject`, `rework` | human verdict |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--reason` | строка |  |  |  | why |
| `--confirm-text` | флаг |  |  |  | the human read every visible string on this PNG and it matches the item copy (needed when OCR is UNVERIFIED) |

### `factory.py diagnostic export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | diagnostic_preview batch directory |

### `factory.py comparison`

Подкоманды: `comparison list`, `comparison freeze`, `comparison interview`, `comparison plan`, `comparison draft`, `comparison approve`, `comparison review`, `comparison render`, `comparison qa`, `comparison blind`, `comparison critic`, `comparison album`

Без аргументов.

### `factory.py comparison list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py comparison freeze`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--check` | флаг |  |  |  | validate frozen scene and label hashes |

### `factory.py comparison interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | UTF-8 JSON answers, plan or pair |
| `--resume` | строка |  |  |  | saved interview JSON to resume or revise |
| `--save` | строка |  |  |  | write interview with answers and next question |
| `--prompts-only` | флаг |  |  |  | print only complete final prompts; incomplete interview refuses |

### `factory.py comparison plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка |  |  |  | UTF-8 JSON answers, plan or pair |
| `--pair` | строка |  |  |  | comma-separated approved scene pair IDs |
| `--angle` | строка |  |  |  | verified angles.json ID |
| `--labels` | строка |  |  |  | exact label pair ID or none; them_us requires explicit selection |
| `--headline` | строка |  |  |  | bank hook ID of at most 10 words, or none |
| `--cta` | строка |  |  |  | exact bank CTA or none |
| `--route` | строка |  |  |  | overlay (default) or generated |
| `--ratios` | строка |  |  |  | 4:5 (default), 9:16 or 4:5,9:16 |
| `--visual` | строка |  |  |  | photo; photographic comparison template |
| `--plate` | строка |  |  |  | approved comparison plate; 4:5 can be centred without crop on 9:16 |
| `--theme` | строка |  |  |  | dark (default) or light overlay, bound to specification SHA |
| `--concepts` | целое |  |  |  | 1, 2 or 3 different scene pairs; ratios do not add concepts |
| `--dry-run` | флаг |  |  |  | compile without writing |

### `factory.py comparison draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | UTF-8 JSON answers, plan or pair |

### `factory.py comparison approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--id` | строка | да |  |  | planned item or custom scene ID |
| `--reviewer` | строка | да |  |  | Max, after actual words from Max |
| `--evidence` | строка | да |  |  | exact human evidence; agents cannot approve |

### `factory.py comparison review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--reviewer` | строка | да |  |  | Max, after actual words from Max |
| `--evidence` | строка | да |  |  | exact human evidence; agents cannot approve |

### `factory.py comparison render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py comparison qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py comparison blind`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--id` | строка | да |  |  | planned item or custom scene ID |
| `--reviewer` | строка | да |  |  | Max, after actual words from Max |
| `--seen` | строка | да |  |  | what Max saw before the brief, including change and implied promise |
| `--understood` | строка | да |  | `yes`, `no` | yes or no; no cannot approve/export |

### `factory.py comparison critic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--id` | строка | да |  |  | planned item or custom scene ID |

### `factory.py comparison album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py lesson-hypothesis`

Подкоманды: `lesson-hypothesis plan`, `lesson-hypothesis report`

Без аргументов.

### `factory.py lesson-hypothesis plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--lesson` | строка | да |  | `L10`, `L6`, `L7`, `L8` | L6 or L7 |
| `--hook` | строка | да |  |  | bank hook ID kept the same in every variant |
| `--angle` | строка | да |  |  | product angle kept the same |
| `--offer` | строка | да |  |  | offer/landing kept the same |
| `--control` | строка |  |  |  | control format (default: character_text for L7, ugc_talking_presenter for L6) |
| `--experiment` | строка |  | `format` | `format`, `texts` | L10: format against control or whole texts on one background |
| `--batch` | строка |  |  |  | L10 texts: approved wall-text pack folder |

### `factory.py lesson-hypothesis report`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--lesson` | строка | да |  | `L10`, `L6`, `L7`, `L8` | L6 or L7 |
| `--plan` | строка |  |  |  | saved plan (state/hypotheses/…json): match files by its hook and angle, draft the decision record |
| `--vif-state` | строка |  | `factory/state-vif` |  | video state root whose registry holds exported lesson-6 clips |

### `factory.py edit`

Подкоманды: `edit plan`, `edit run`, `edit composite`, `edit qa`, `edit verdict`, `edit export`, `edit copy-draft`, `edit copy-approve`, `edit asset-review`

Без аргументов.

### `factory.py edit plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--from` | строка | да |  |  | current approved factory creative ID |
| `--file` | строка | да |  |  | typed edit JSON, including exact text-block rectangles |
| `--executor` | строка |  | `chatgpt` | `local`, `chatgpt`, `higgsfield` | existing image executor or deterministic local operations |
| `--model` | строка |  |  | `nano_banana_2`, `nano_banana_pro` | captured HF image-edit model |
| `--source-batch` | строка |  |  |  | approved factory template batch for local recomposition |
| `--request-review` | строка |  |  |  | Max-reviewed exact HF request-preview JSON; never copy approval |

### `factory.py edit run`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | typed edit batch directory |
| `--confirm-images` | целое |  |  |  | exact image count, only after explicit user consent; ChatGPT subscription |
| `--meaning` | строка |  |  |  | карточка смысла со ссылками на досье (factory.py meaning check); без неё новая правка не отправляется |
| `--no-meaning` | строка |  |  |  | осознанный обход проверки смысла: причина пишется в meaning.json партии |
| `--geo` | строка |  |  |  | страна аудитории, например US или AU,CA,GB: обещание удаления только для US |

### `factory.py edit composite`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | typed edit batch directory |

### `factory.py edit qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | typed edit batch directory |

### `factory.py edit verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | typed edit batch directory |
| `--v` | строка | да |  | `approve`, `reject`, `rework` | human verdict on B, independent of A |
| `--reviewer` | строка | да |  |  | human reviewer (max for copy) |
| `--evidence` | строка | да |  |  | actual words authorizing this decision |

### `factory.py edit export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | typed edit batch directory |

### `factory.py edit copy-draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | copy JSON or SHA-bound draft |
| `--language` | строка | да |  |  | target language code |
| `--dest` | строка | да |  |  | draft JSON path; draft does not permit generation |

### `factory.py edit copy-approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--reviewer` | строка | да |  |  | human reviewer (max for copy) |
| `--evidence` | строка | да |  |  | actual words authorizing this decision |
| `--file` | строка | да |  |  | copy JSON or SHA-bound draft |

### `factory.py edit asset-review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--reviewer` | строка | да |  |  | human reviewer (max for copy) |
| `--evidence` | строка | да |  |  | actual words authorizing this decision |
| `--from` | строка | да |  |  | approved own UI creative ID |
| `--file` | строка | да |  |  | actual UI state, funnel, capture date and first-screen SHA facts JSON |

### `factory.py wall-text`

Подкоманды: `wall-text interview`, `wall-text brief`, `wall-text draft`, `wall-text review`, `wall-text approve`, `wall-text list`, `wall-text pack`, `wall-text render`, `wall-text qa`, `wall-text album`, `wall-text verdict`, `wall-text export`, `wall-text broll`

Без аргументов.

### `factory.py wall-text interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--session` | строка |  | `factory/state/wall-text/interview.json` |  | local interview JSON path |
| `--answers` | строка |  | `{}` |  | JSON object; preserves earlier answers, asks one missing question |

### `factory.py wall-text brief`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--session` | строка |  | `factory/state/wall-text/interview.json` |  | local interview JSON path |
| `--angle` | строка | да |  |  | angle |

### `factory.py wall-text draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--session` | строка |  | `factory/state/wall-text/interview.json` |  | local interview JSON path |
| `--angle` | строка | да |  |  | angle |
| `--text` | строка | да |  |  | exact complete paragraph including optional ending |
| `--pattern` | строка | да |  | `A`, `B`, `C`, `D`, `E` | pattern |
| `--soft-ending` | строка |  |  |  | exact approved last line already included in --text |
| `--source` | строка | да |  | `agent`, `human` | source |

### `factory.py wall-text review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | id |
| `--by` | строка | да |  |  | named reviewer; approve/verdict require max |
| `--saved` | строка | да |  | `yes`, `no` | saved |
| `--read-on` | строка | да |  | `yes`, `no` | read on |
| `--honest` | строка | да |  | `yes`, `no` | honest |
| `--note` | строка | да |  |  | review of naturalness, pattern meaning, mobile reading and honesty |

### `factory.py wall-text approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | id |
| `--by` | строка | да |  |  | named reviewer; approve/verdict require max |
| `--evidence` | строка | да |  |  | Max own words, never synthesized approval |

### `factory.py wall-text list`

Без аргументов.

### `factory.py wall-text pack`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--background` | строка | да |  |  | anim art ID or broll:ID |
| `--texts` | строка | да |  |  | comma-separated approved bank IDs, maximum five |
| `--style` | строка |  | `shadow` | `shadow`, `outline`, `box`, `editorial` | style |
| `--placement` | строка |  | `center` | `center`, `upper_third` | placement |
| `--align` | строка |  |  | `center`, `left` | paragraph alignment; default from wall-text preset (center) |
| `--duration-s` | целое |  | `30` |  | allowed durations are owned by presets/wall_text.json |
| `--motion` | строка |  | `breathe` | `push`, `drift`, `breathe` | motion |
| `--repeat` | строка |  |  | `loop`, `pingpong` | explicit short-clip repeat policy |
| `--crop` | строка |  |  | `center_cover` | explicit 9:16 crop policy for video |
| `--out` | строка |  | `factory/out-wall-text` |  | out |

### `factory.py wall-text render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch |

### `factory.py wall-text qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch |

### `factory.py wall-text album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch |

### `factory.py wall-text verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | id |
| `--by` | строка | да |  |  | named reviewer; approve/verdict require max |
| `--evidence` | строка | да |  |  | Max own words, never synthesized approval |
| `--batch` | строка | да |  |  | batch |
| `--value` | строка | да |  | `approve`, `reject` | value |

### `factory.py wall-text export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | batch |

### `factory.py wall-text broll`

Подкоманды: `wall-text broll add`, `wall-text broll list`, `wall-text broll inspect`, `wall-text broll verify`

Без аргументов.

### `factory.py wall-text broll add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | unique local clip ID |
| `--file` | строка | да |  |  | local MP4 inside workspace |
| `--source` | строка |  |  |  | origin and usage basis |
| `--generated-by` | строка |  |  |  | generator provenance if applicable; no generation is called |
| `--by` | строка | да |  |  | human reviewer name |
| `--evidence` | строка | да |  |  | human approval after viewing the clip |
| `--crop` | строка |  |  | `center_cover` | explicit approved crop to 9:16 |

### `factory.py wall-text broll list`

Без аргументов.

### `factory.py wall-text broll inspect`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | unique local clip ID |

### `factory.py wall-text broll verify`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--id` | строка | да |  |  | unique local clip ID |

### `factory.py explainer`

Подкоманды: `explainer capabilities`, `explainer new`, `explainer make`, `explainer qa`, `explainer status`, `explainer export`, `explainer preview`, `explainer verdict`

Без аргументов.

### `factory.py explainer capabilities`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | print structured JSON |

### `factory.py explainer new`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--template` | строка | да |  | `spam_calls` | scene template ID |
| `--script` | строка |  |  |  | custom lines JSON [{scene, say, cap}] keeping the template scenes in order; needs --evidence |
| `--evidence` | строка |  |  |  | whose words approved the custom script (stored in the batch) |
| `--voice` | строка |  |  |  | Microsoft neural voice name, e.g. en-US-AndrewNeural (default: the template voice) |
| `--rate` | целое |  |  |  | speech rate in percent, -30..30, e.g. -6 (default: the template rate) |
| `--formats` | список |  |  | `wide`, `square` | subset of the template formats |
| `--out` | строка |  | `factory/out-explainer` |  | output root inside factory/ |

### `factory.py explainer make`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |
| `--formats` | список |  |  | `wide`, `square` | render only these formats |
| `--force` | флаг |  |  |  | render again even when nothing changed |

### `factory.py explainer qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |

### `factory.py explainer status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |

### `factory.py explainer export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |

### `factory.py explainer preview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |
| `--at` | список | да |  |  | seconds from the start |
| `--format` | строка |  | `wide` | `wide`, `square` | frame format |

### `factory.py explainer verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | explainer batch directory (out-explainer/EXP-…) |
| `--v` | строка | да |  | `approve`, `reject`, `rework` | human verdict |
| `--reviewer` | строка | да |  |  | human reviewer (max, cp) |
| `--evidence` | строка | да |  |  | the reviewer's actual words |

### `factory.py catalog`

Подкоманды: `catalog list`, `catalog route`, `catalog show`, `catalog samples`

Без аргументов.

### `factory.py catalog list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print JSON |

### `factory.py catalog route`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<ask>` | строка | да |  |  | the request in plain words |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print JSON |

### `factory.py catalog show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | format id from catalog list |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print JSON |

### `factory.py catalog samples`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print JSON |
| `--missing` | флаг |  |  |  | show only formats with no sample or a lost file |

### `factory.py reference`

Подкоманды: `reference find`, `reference take`, `reference image`, `reference video`, `reference show`, `reference list`, `reference prompt`, `reference slots`, `reference template`, `reference plan`, `reference adapt`, `reference review`, `reference check`, `reference compare`, `reference variety`, `reference library`, `reference formats`, `reference format`, `reference spread`, `reference capabilities`

Без аргументов.

### `factory.py reference find`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--source` | строка |  | `adradar` | `adradar`, `own`, `refs`, `cards`, `library`, `runneth`, `all`, `everything` | where to look: competitor base, our creatives, the registry, stored cards, the public library, the Runneth library, all merged (all/everything adds library and runneth) |
| `--media` | строка |  |  | `image`, `video` | only images (and carousels) or only videos |
| `--query` | строка |  |  |  | free text a row must match, or a meaning search over the competitor base |
| `--direction` | строка |  |  |  | Направление id or Russian or English name |
| `--angle` | строка |  |  |  | Угол id or Russian or English name |
| `--format` | строка |  |  |  | Формат slug, code, Russian or English name |
| `--vf` | строка |  |  |  | visual format token of the public library, or a Runneth tag |
| `--category` | строка |  |  |  | Runneth category, a case-insensitive substring |
| `--season` | строка |  |  |  | library file season, e.g. bfcm or evergreen |
| `--offer` | строка |  |  |  | library file offer, e.g. amount-off |
| `--fit` | строка |  |  | `yes`, `no`, `person`, `risk` | library rows only: keep rows whose first format has this fit |
| `--any-fit` | флаг |  |  |  | library rows: also keep formats that do not fit the service |
| `--brand` | строка |  |  |  | brand name to keep |
| `--min-days` | целое |  |  |  | keep only creatives displayed at least this many days |
| `--live` | флаг |  |  |  | keep only creatives still running |
| `--kept` | флаг |  |  |  | keep only long-running creatives |
| `--niches` | строка |  | `ours` | `ours`, `other`, `all` | ours: other niches dropped, other: only them, all: both |
| `--medium` | строка |  |  |  | card medium or video format to keep |
| `--limit` | целое |  | `12` |  | maximum number of references to return |
| `--per-brand` | целое |  | `2` |  | at most this many rows from one brand |
| `--per-format` | целое |  | `3` |  | at most this many rows with one first Формат |
| `--min-purchases` | целое |  | `2` |  | own creatives: keep only those with at least this many purchases |
| `--sheet` | строка |  |  |  | write a self-contained HTML sheet of the picked references here |
| `--save` | строка |  |  |  | write the picked rows as JSON so take can read them |
| `--json` | флаг |  |  |  | print the picked rows as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference take`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка |  |  |  | reference id from find: a_... competitor, R123 registry, else our creative |
| `--from-file` | строка |  |  |  | JSON list written by find --save to look the row up in |
| `--source-kind` | строка |  |  | `adradar`, `own`, `refs` | override how the row is treated |
| `--top` | целое |  |  |  | take the first N rows of --from-file, one shared spend limit |
| `--backend` | строка |  |  | `openrouter`, `codex` | vision backend to use |
| `--model` | строка |  |  |  | vision model id to request |
| `--force` | флаг |  |  |  | ignore a stored card for the same file and call vision again |
| `--max-cost` | число |  |  |  | spend cap in USD shared by every row taken |
| `--json` | флаг |  |  |  | print the stored records as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference image`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | local PNG, JPEG or WebP image to decompose |
| `--source` | строка |  |  |  | where this image came from, for the record |
| `--backend` | строка |  |  | `openrouter`, `codex` | vision backend to use |
| `--model` | строка |  |  |  | vision model id to request |
| `--force` | флаг |  |  |  | ignore a stored card for the same file and call vision again |
| `--max-cost` | число |  |  |  | maximum spend in USD for this run |
| `--json` | флаг |  |  |  | print the stored record as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference video`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | local MP4 or MOV video to decompose |
| `--source` | строка |  |  |  | where this video came from, for the record |
| `--transcript` | строка |  |  |  | known transcript text for the whole video; skips ASR |
| `--transcript-file` | строка |  |  |  | read the known transcript from this file; skips ASR |
| `--no-asr` | флаг |  |  |  | do not run speech recognition for this video |
| `--backend` | строка |  |  | `openrouter`, `codex` | vision backend to use |
| `--model` | строка |  |  |  | vision model id to request |
| `--force` | флаг |  |  |  | ignore a stored card for the same file and call vision again |
| `--max-cost` | число |  |  |  | maximum spend in USD for this run |
| `--json` | флаг |  |  |  | print the stored record as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--json` | флаг |  |  |  | print the stored record as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | print every stored record as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference prompt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--hook` | строка |  |  |  | approved bank hook id, e.g. H001 |
| `--sub` | строка |  |  |  | approved bank subhead text |
| `--cta` | строка |  |  |  | approved bank call to action text |
| `--body` | список |  |  |  | approved bank body text, repeat once per line |
| `--line` | список |  |  |  | video card: ROLE:CLIP:HOOK with ROLE speech or screen |
| `--ratio` | строка |  |  |  | output ratio for the new image, e.g. 1:1 |
| `--video-model` | строка |  | `kling3_0` |  | video model for a video card pack, e.g. kling3_0 |
| `--adapt` | флаг |  |  |  | adapt the visual idea to our product first, with a small extra spend |
| `--angle` | строка |  |  |  | direction of the ad for --adapt, e.g. spam_calls |
| `--max-cost` | число |  |  |  | spend cap in USD for the automatic adaptation |
| `--save` | строка |  |  |  | write the compiled prompt to this file |
| `--json` | флаг |  |  |  | print the compiled prompt and its metadata as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference slots`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--json` | флаг |  |  |  | print the slots as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference template`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--ratio` | строка |  |  |  | output ratio for the new image, e.g. 1:1 |
| `--video-model` | строка |  | `kling3_0` |  | video model for a video card template, e.g. kling3_0 |
| `--adapt` | флаг |  |  |  | adapt the visual idea to our product first, with a small extra spend |
| `--angle` | строка |  |  |  | direction of the ad for --adapt, e.g. spam_calls |
| `--max-cost` | число |  |  |  | spend cap in USD for the automatic adaptation |
| `--save` | строка |  |  |  | write the template prompt to this file |
| `--json` | флаг |  |  |  | print the template prompt and its slots as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--hook` | строка |  |  |  | approved bank hook id, e.g. H001 |
| `--hooks` | строка |  |  |  | comma-separated bank hook ids; combined with --hook |
| `--sub` | строка |  |  |  | approved bank subhead text |
| `--cta` | строка |  |  |  | approved bank call to action text |
| `--body` | список |  |  |  | approved bank body text, repeat once per line |
| `--approved-copy` | строка |  |  |  | JSON file of a copy Max approved in chat: reviewer, evidence, copy, angle |
| `--ratio` | строка |  |  |  | output ratio for the new image, e.g. 1:1 |
| `--with-ref` | строка |  |  |  | registry id, e.g. R123, sent as a layout reference only |
| `--adapt` | флаг |  |  |  | adapt the visual idea to our product first, with a small extra spend |
| `--angle` | строка |  |  |  | direction of the ad for --adapt, e.g. spam_calls |
| `--max-cost` | число |  |  |  | spend cap in USD for the automatic adaptation |
| `--meaning` | строка |  |  |  | meaning card approved by a human (factory.py meaning) |
| `--no-meaning` | строка |  |  |  | skip the meaning review: the reason is written into the batch |
| `--json` | флаг |  |  |  | print the planned batch as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference adapt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id or a unique prefix of at least 6 characters |
| `--angle` | строка |  |  |  | direction of the ad, e.g. spam_calls |
| `--force` | флаг |  |  |  | ignore a stored adaptation and call the model again |
| `--max-cost` | число |  |  |  | spend cap in USD for this run |
| `--json` | флаг |  |  |  | print the adapted fields as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference review`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | reference_copy batch directory |
| `--reviewer` | строка | да |  |  | Max (or another human), never an agent |
| `--evidence` | строка | да |  |  | the words of the human who read the exact prompts (at least 12 characters) |
| `--id` | список |  |  |  | review only this item id; repeatable, default all items |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--batch` | строка | да |  |  | reference_copy batch directory |
| `--json` | флаг |  |  |  | print the reasons as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference compare`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<ref_id>` | строка |  |  |  | stored card id or its first 6 characters (see reference list) |
| `<image>` | строка |  |  |  | local PNG, JPEG or WebP image to compare |
| `--batch` | строка |  |  |  | compare every item of a reference_copy batch that has a local image |
| `--expected` | список |  |  |  | expected visible text; repeatable, excluded from the copied list |
| `--backend` | строка |  |  | `openrouter`, `codex` | vision backend to use |
| `--model` | строка |  |  |  | vision model id to request |
| `--max-cost` | число |  |  |  | maximum spend in USD for this run |
| `--json` | флаг |  |  |  | print the comparison as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference variety`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<files>` | список | да |  |  | local image files to measure |
| `--batch` | строка |  |  |  | use the local images of this reference_copy batch |
| `--threshold` | число |  | `0.68` |  | pair similarity at or above which two images form one group |
| `--json` | флаг |  |  |  | print the groups as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference library`

Подкоманды: `reference library sync`, `reference library index-runneth`

Без аргументов.

### `factory.py reference library sync`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | print the fetched counts as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference library index-runneth`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--pages` | строка |  |  |  | root folder of the saved pages, containing library/ |
| `--json` | флаг |  |  |  | print the indexed counts as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference formats`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--fit` | строка |  |  | `yes`, `no`, `person`, `risk` | only formats with this fit |
| `--json` | флаг |  |  |  | print the format rows as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference format`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<token>` | строка | да |  |  | format token, e.g. post-it |
| `--json` | флаг |  |  |  | print the format card as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference spread`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--media` | строка | да |  | `image`, `video` | examples must exist for this media |
| `--direction` | строка | да |  |  | Направление for the competitor examples |
| `--query` | строка |  |  |  | free text for the competitor and Runneth examples |
| `--per-format` | целое |  | `2` |  | at most this many examples per source per format |
| `--limit` | целое |  | `12` |  | maximum number of formats to return |
| `--sheet` | строка |  |  |  | write a self-contained HTML sheet of the formats here |
| `--save` | строка |  |  |  | write the format rows as JSON |
| `--json` | флаг |  |  |  | print the format rows as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py reference capabilities`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | print the report as JSON |
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py matrix`

Подкоманды: `matrix samples`, `matrix draw`, `matrix meaning`, `matrix trends`, `matrix adheart-top`, `matrix adapt`, `matrix adapt-set`, `matrix adapt-page`, `matrix adapt-bases`, `matrix adheart-search`, `matrix chain-check`, `matrix critic`, `matrix critic-blind`, `matrix card-new`, `matrix card-set`, `matrix card-advance`, `matrix card-back`, `matrix card-show`, `matrix card-board`, `matrix list`, `matrix refs`, `matrix plan`, `matrix formats`, `matrix format`, `matrix concepts`, `matrix coverage`, `matrix multiply`

Без аргументов.

### `factory.py matrix samples`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix draw`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--sample` | строка | да |  |  | sample key from matrix samples, like cat or noom |
| `--meaning` | строка |  |  |  | meaning card approved by a human |
| `--no-meaning` | строка |  |  |  | skip the meaning review, with the reason |
| `--timeout` | целое |  | `900` |  | seconds to wait for the browser |

### `factory.py matrix meaning`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--input` | строка | да |  |  | JSON list of items with id, d (direction), text |
| `--output` | строка | да |  |  | where to write the verdicts |

### `factory.py matrix trends`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--min-ads` | целое |  | `5` |  | ignore groups with fewer live ads |
| `--db` | строка |  | `C:\Users\Max\ai-stack\adradar\data\adradar.sqlite` |  | AdRadar database |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix adheart-top`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--dir` | строка | да |  |  | папка с сохранёнными поисками *__*.json |
| `--niche` | строка |  |  |  | оставить только эту нишу |
| `--top` | целое |  | `30` |  | сколько показать (по умолчанию 30) |
| `--json` | флаг |  |  |  | вывести строки как JSON |

### `factory.py matrix adapt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<ad_id>` | строка | да |  |  | идентификатор объявления из adheart-top |
| `--dir` | строка | да |  |  | папка с сохранёнными поисками *__*.json |
| `--direction` | строка | да |  | `SP`, `SC`, `LK`, `DB`, `FS`, `ID` | код направления: SP, SC, LK, DB, FS, ID |
| `--out` | строка |  | `factory/out/adapt` |  | куда писать результат |
| `--state` | строка |  | `factory/state` |  | папка состояния (журнал трат) |
| `--base` | строка |  |  |  | готовая фотография-основа для кадра |
| `--max-cost` | число |  | `0.05` |  | потолок трат на один запрос к зрению |

### `factory.py matrix adapt-set`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<ad_id>` | строка | да |  |  | идентификатор объявления из adheart-top |
| `--dir` | строка | да |  |  | папка с сохранёнными поисками *__*.json |
| `--out` | строка | да |  |  | куда писать результат |
| `--directions` | строка |  | `SP,SC,LK,DB,FS,ID` |  | коды направлений через запятую (по умолчанию все шесть) |
| `--state` | строка |  | `factory/state` |  | папка состояния (журнал трат) |
| `--base` | строка |  |  |  | готовая фотография-основа для кадра |
| `--max-cost` | число |  | `0.05` |  | потолок трат на один запрос к зрению |

### `factory.py matrix adapt-page`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка | да |  |  | папка с образцами и версиями; туда пишется page.html |

### `factory.py matrix adapt-bases`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка | да |  |  | папка с образцами и разметками *_layout.json |
| `--batch-id` | строка | да |  |  | идентификатор партии, например BS-20260101-01 |
| `--gen-root` | строка | да |  |  | корень генерации: туда пишется out/<batch-id>/batch.json |
| `--reviewer` | строка | да |  |  | кто утверждает копирайт |
| `--evidence` | строка | да |  |  | основание утверждения; без него argparse отказывает |

### `factory.py matrix adheart-search`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<domains>` | список | да |  |  | advertiser sites, for example hims.com |
| `--niche` | строка |  | `other` |  | niche name used in the saved file name |
| `--out` | строка | да |  |  | folder for saved searches |
| `--confirm-searches` | целое | да |  |  | how many new paid searches Max allowed |

### `factory.py matrix chain-check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | JSON карточки или списка карточек |

### `factory.py matrix critic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | JSON одной карточки или списка карточек |
| `--out` | строка | да |  |  | куда писать critic.json и critic.md |
| `--model` | строка |  | `anthropic/claude-sonnet-5.5` |  | модель критика (по умолчанию anthropic/claude-sonnet-5.5) |
| `--max-cost` | число |  | `0.5` |  | потолок трат на один запрос |
| `--state` | строка |  | `factory/state` |  | папка состояния (журнал трат) |

### `factory.py matrix critic-blind`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<file>` | строка | да |  |  | JSON-список карточек {id, image, group?, purchases?, spend?} |
| `--out` | строка | да |  |  | куда писать critic.json и critic.md |
| `--model` | строка |  | `anthropic/claude-sonnet-5.5` |  | модель критика (по умолчанию anthropic/claude-sonnet-5.5) |
| `--max-cost` | число |  | `1.0` |  | потолок трат на один запрос |
| `--state` | строка |  | `factory/state` |  | папка состояния (журнал трат) |

### `factory.py matrix card-new`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id (letters, digits, underscore, hyphen) |
| `--ref-image` | строка | да |  |  | path or URL to the reference image |
| `--ref-url` | строка |  |  |  | URL of the reference ad |
| `--ref-note` | строка |  |  |  | one-phrase human note why this reference works |
| `--ref-score` | число |  |  |  | optional reference score |
| `--no-photo` | флаг |  |  |  | skip base stage (text-only creative) |
| `--state` | строка |  |  |  | state root folder (default: ROOT/state) |

### `factory.py matrix card-set`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id |
| `--stage` | строка | да |  | `ref`, `idea`, `base`, `render`, `critic`, `approved`, `variations` | stage to set fields for |
| `--file` | строка | да |  |  | JSON file with fields |
| `--by` | строка | да |  |  | who sets the fields (agent or max) |
| `--state` | строка |  |  |  | state root folder |

### `factory.py matrix card-advance`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id |
| `--by` | строка | да |  |  | who approves (use "max" for gates) |
| `--evidence` | строка |  |  |  | evidence for gate transitions |
| `--state` | строка |  |  |  | state root folder |

### `factory.py matrix card-back`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id |
| `--stage` | строка | да |  | `ref`, `idea`, `base`, `render`, `critic`, `approved`, `variations` | target stage to roll back to |
| `--note` | строка | да |  |  | reason for the rollback |
| `--by` | строка | да |  |  | who orders the rollback |
| `--state` | строка |  |  |  | state root folder |

### `factory.py matrix card-show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `<id>` | строка | да |  |  | card id |
| `--state` | строка |  |  |  | state root folder |

### `factory.py matrix card-board`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--state` | строка |  |  |  | state root folder |

### `factory.py matrix list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix refs`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--direction` | строка | да |  |  | pain: spam_calls, scammers, leaks, data_brokers, fake_sites, identity_theft |
| `--limit` | целое |  | `12` |  | how many formats to show |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--direction` | строка | да |  |  | pain: spam_calls, scammers, leaks, data_brokers, fake_sites, identity_theft |
| `--n` | целое |  | `8` |  | images in the batch |
| `--fresh` | флаг |  |  |  | only move executions from other pains |
| `--executions` | строка |  |  |  | comma list: only these executions |
| `--exclude` | строка |  |  |  | recipe ids to skip |
| `--runneth` | флаг |  |  |  | only formats that lead Runneth across all niches, best first |
| `--batch-id` | строка |  |  |  | write the batch under this id, like MX-20261103-01, or auto for the next free MX-<today>-NN |
| `--reviewer` | строка |  |  |  | who approved the copy |
| `--evidence` | строка |  |  |  | Max's actual words |
| `--meaning` | строка |  |  |  | meaning card approved by a human, needed to write a batch |
| `--no-meaning` | строка |  |  |  | skip the meaning review: the reason is written into the batch |
| `--out` | строка |  | `factory/out` |  | batches folder |
| `--state` | строка |  | `factory/state` |  | factory state folder |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix formats`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--static` | флаг |  |  |  | only formats a static image can carry |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix format`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--slug` | строка | да |  |  | format slug from the bank, like statistic or meme |
| `--limit` | целое |  | `5` |  | how many static examples to show |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix concepts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix coverage`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--concept` | строка |  |  |  | only this concept, like FC02 |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py matrix multiply`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--concept` | строка | да |  |  | concept id from presets/format_concepts.json, like FC01 |
| `--variants` | строка |  |  |  | comma list: only these variant ids, like FC01_1,FC01_3 |
| `--directions` | строка |  |  |  | comma list: only variants in these direction codes, like SP,LK |
| `--not-drawn` | флаг |  |  |  | skip variants already drawn: a batch.json under --out has format_concept:<variant id> and img/<item id>.png next to it |
| `--batch-id` | строка |  |  |  | write the batch under this id, like MX-20261103-01, or auto for the next free MX-<today>-NN |
| `--reviewer` | строка |  |  |  | who approved the copy |
| `--evidence` | строка |  |  |  | Max's actual words |
| `--meaning` | строка |  |  |  | meaning card approved by a human, needed to write a batch |
| `--no-meaning` | строка |  |  |  | skip the meaning review: the reason is written into the batch |
| `--out` | строка |  | `factory/out` |  | batches folder |
| `--state` | строка |  | `factory/state` |  | factory state folder |
| `--json` | флаг |  |  |  | machine-readable output |

### `factory.py infographic`

Подкоманды: `infographic refs`, `infographic ideas`, `infographic show`, `infographic brief`, `infographic import`, `infographic plan`, `infographic render`, `infographic album`, `infographic verdict`

Без аргументов.

### `factory.py infographic refs`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py infographic ideas`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--n` | целое |  | `5` |  | number of ideas |
| `--file` | строка |  |  |  | custom ideas pool JSON |

### `factory.py infographic show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--idea` | строка | да |  |  | idea ID like IG03 |
| `--refine` | строка |  |  |  | comma-separated ops: less,figures |
| `--ratio` | строка |  | `4:5` |  | aspect ratio |
| `--cta` | строка |  |  |  | override default CTA |
| `--file` | строка |  |  |  | ideas file (for custom pool) |

### `factory.py infographic brief`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--funnel` | список |  |  |  | funnel to include (repeatable) |

### `factory.py infographic import`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--file` | строка | да |  |  | ideas JSON file |

### `factory.py infographic plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--idea` | строка | да |  |  | idea ID |
| `--refine` | строка |  |  |  | comma-separated refine ops |
| `--ratio` | строка |  | `4:5` |  | aspect ratio |
| `--cta` | строка |  |  |  | override default CTA |
| `--file` | строка |  |  |  | ideas file |
| `--route` | строка |  | `local` |  | route (local only) |

### `factory.py infographic render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py infographic album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `factory.py infographic verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--id` | строка | да |  |  | item ID |
| `--value` | строка | да |  | `approve`, `reject`, `rework` | human verdict |
| `--reviewer` | строка | да |  |  | human reviewer |
| `--reason` | строка |  |  |  | why |
| `--confirm-text` | флаг |  |  |  | human read every visible string |

### `factory.py callout`

Подкоманды: `callout structures`, `callout candidates`, `callout variants`, `callout drafts`, `callout show`, `callout plan`, `callout render`, `callout album`, `callout verdict`

Без аргументов.

### `factory.py callout structures`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py callout candidates`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py callout variants`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--cta` | строка |  |  |  | another bank CTA of at most four words (default: the first bank CTA) |
| `--n` | целое |  | `4` |  | number of variants (lesson default 4) |

### `factory.py callout drafts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py callout show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--cta` | строка |  |  |  | another bank CTA of at most four words (default: the first bank CTA) |
| `--id` | строка | да |  |  | candidate ID, e.g. CO1 |

### `factory.py callout plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--cta` | строка |  |  |  | another bank CTA of at most four words (default: the first bank CTA) |
| `--ids` | строка |  |  |  | comma-separated candidate IDs (default: the four chosen by variants) |

### `factory.py callout render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | callout batch directory |

### `factory.py callout album`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | callout batch directory |

### `factory.py callout verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--batch` | строка | да |  |  | callout batch directory |
| `--id` | строка | да |  |  | item ID |
| `--value` | строка | да |  | `approve`, `reject`, `rework` | human verdict |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--reason` | строка |  |  |  | why |
| `--confirm-text` | флаг |  |  |  | the human read every string on this PNG (only for UNVERIFIED text) |

### `factory.py longread`

Подкоманды: `longread rules`, `longread posts`, `longread approve`, `longread preview`

Без аргументов.

### `factory.py longread rules`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py longread posts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |

### `factory.py longread approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--id` | строка | да |  |  | post ID, e.g. A |
| `--reviewer` | строка | да |  |  | Max (a human), never an agent |
| `--evidence` | строка | да |  |  | the human words approving this exact post |

### `factory.py longread preview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `--id` | строка | да |  |  | post ID, e.g. A |
| `--dest` | строка | да |  |  | output folder for the preview PNG |

## vif.py

Команды: `plan`, `order`, `recipes`, `queue`, `brand`, `audit`, `review-media`, `submit`, `wait`, `recover`, `release`, `fetch`, `status`, `cost`, `ledger`, `render`, `timeline`, `qa`, `asr`, `package`, `assemble`, `preflight`, `models`, `model-plan`, `video-prompt`, `image-edit`, `prompt-test`, `revision-set`, `physical-hook`, `physical-hook start`, `physical-hook lock`, `physical-hook keyframe`, `physical-hook qc`, `physical-hook video`, `physical-hook video-qc`, `physical-hook revise`, `physical-hook audit`, `physical-hook concat`, `physical-hook reveal`, `avatar`, `avatar draft`, `avatar select-speaker`, `avatar approve`, `avatar stage`, `avatar pip`, `avatar quiz`, `emotion-hook`, `emotion-hook start`, `emotion-hook lock`, `emotion-hook keyframe`, `emotion-hook qc`, `emotion-hook video`, `emotion-hook video-qc`, `emotion-hook caption`, `emotion-hook verdict`, `emotion-hook export`, `voice-video`, `voice-video voice`, `voice-video voice add`, `voice-video voice list`, `voice-video recipes`, `voice-video plan`, `voice-video sheet`, `ugc-story`, `ugc-story reference-plan`, `ugc-story reference-status`, `ugc-story reference-qa`, `ugc-story reference-approve`, `ugc-story reference-derive`, `ugc-story reference-batch`, `ugc-story reference-export`, `ugc-story post-start`, `ugc-story post-stems`, `ugc-story post-voice`, `ugc-story post-translate-export`, `ugc-story post-translate-import`, `ugc-story post-music`, `ugc-story post-subtitles`, `ugc-story examples`, `ugc-story interview`, `ugc-story plan`, `ugc-story package`, `ugc-story assemble`, `ugc-story video-qa`, `broll`, `broll interview`, `broll brief`, `broll plan`, `broll check`, `broll revise`, `broll compile`, `broll reference-plan`, `broll bible-approve`, `broll reference-qa`, `broll reference-approve`, `broll reference-batch`, `broll request`, `broll clip-qa`, `broll register`, `podcast`, `podcast capabilities`, `podcast plan`, `podcast show`, `podcast script-approve`, `podcast assets`, `podcast package`, `podcast frames`, `podcast lint`, `podcast last-frame`, `podcast voices`, `podcast animatic`, `podcast assemble`, `podcast qa`, `podcast sheet`, `vcopy`, `vcopy new`, `vcopy check`, `vcopy animatic`, `vcopy compare`, `vcopy brief`, `vcopy assemble`, `vcopy status`, `vcopy text`, `vcopy text render`, `vcopy text qa`, `rescue`, `rescue tools`, `rescue diagnose`, `rescue plan`, `rescue extract`, `rescue clean`, `rescue mux`, `rescue check`, `mascot-story`, `mascot-story dna`, `mascot-story scripts`, `mascot-story approve`, `mascot-story storyboard`, `mascot-story animatic`

### `vif.py plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--disclosure` | строка |  |  | `omit`, `allow` | allow explicitly restores template disclosure; default omit |
| `--request` | строка |  |  |  | legacy request JSON (see VIDEO.md) |
| `--concept` | строка |  |  |  | concept ID, e.g. C01 |
| `--from-file` | строка |  |  |  | concept experiment rows JSON array |
| `--budget-credits` | число |  |  |  | planning budget in credits; does not authorize spending |
| `--recipe` | строка |  |  |  | video recipe ID |
| `--vary` | строка |  |  |  | axis to vary independently |
| `--n` | целое |  | `1` |  | number of planned variants or items |
| `--change` | список |  |  |  | axis=value; repeat for independent base controls |
| `--dry` | флаг |  |  |  | plan only, never enqueue (out/dry/<REQ>) |
| `--research` | строка |  |  |  | research recipes file; 'none' = built-ins only (default: presets/video/recipes_research.json if imported) |

### `vif.py order`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `<text>` | строка | да |  |  | chat shorthand, e.g. "static 6 angle=spam_calls; video 2 recipe=faceless_voiced_montage duration=15; budget=40" |
| `--dry` | флаг |  |  |  | check and plan without committing a batch |
| `--research` | строка |  |  |  | local research recipes file |

### `vif.py recipes`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `<action>` | строка |  | `list` | `list`, `import` | operation to perform |
| `--file` | строка |  |  |  | local input file |
| `--dest` | строка |  |  |  | local destination directory or file |
| `--research` | строка |  |  |  | local research recipes file |
| `--json` | флаг |  |  |  | print structured JSON |

### `vif.py queue`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--json` | флаг |  |  |  | print structured JSON |

### `vif.py brand`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py audit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `vif.py review-media`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--index` | строка | да |  |  | comma-separated fetched indexes inspected by Max |
| `--reviewer` | строка | да |  | `max` | explicit human reviewer |
| `--evidence` | строка | да |  |  | Max decision to reuse these exact files as identity references |

### `vif.py submit`

Submit spends credits only after explicit user consent.

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--phase` | строка |  |  |  | output experiment label, e.g. A |
| `--outputs` | строка |  |  |  | comma-separated output ids |
| `--confirm-credits` | число |  |  |  | explicit Max go amount for lesson model plans; cap is not consent |
| `--budget-name` | строка |  |  |  | approved ledger budget name |
| `--override-order` | флаг |  |  |  | override phase order only with explicit user consent and a note |
| `--note` | строка |  |  |  | evidence or explanation for this operation |
| `--index` | строка |  |  |  | comma-separated indexes (default: every submittable one) |
| `--limit` | целое |  |  |  | submit at most N items this run |
| `--meaning` | строка |  |  |  | meaning card with dossier refs (factory.py meaning check); a new batch is refused without it |
| `--no-meaning` | строка |  |  |  | deliberate bypass of the meaning check: the reason goes to meaning.json of the batch |
| `--geo` | строка |  |  |  | audience country, e.g. US or AU,CA,GB: a removal promise is US-only |

### `vif.py wait`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--phase` | строка |  |  |  | output experiment label, e.g. A |
| `--outputs` | строка |  |  |  | comma-separated output ids |
| `--index` | строка |  |  |  | comma-separated indexes |
| `--timeout` | число |  | `600` |  | maximum wait in seconds |
| `--interval` | число |  | `5` |  | seconds between status polls |

### `vif.py recover`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--adopt` | флаг |  |  |  | adopt the single exact candidate job (full recorded request fingerprint; get/result URL verified) |

### `vif.py release`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--index` | строка | да |  |  | item indexes for this operation |
| `--note` | строка |  |  |  | evidence or explanation for this operation |

### `vif.py fetch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--phase` | строка |  |  |  | output experiment label, e.g. A |
| `--outputs` | строка |  |  |  | comma-separated output ids |
| `--index` | строка |  |  |  | comma-separated indexes |

### `vif.py status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--json` | флаг |  |  |  | print structured JSON |

### `vif.py cost`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |

### `vif.py ledger`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `<action>` | строка | да |  | `init`, `show`, `set-cap`, `budget` | operation to perform |
| `<budget_action>` | строка |  |  | `add` | named budget operation |
| `--name` | строка |  |  |  | named ledger budget |
| `--credits` | число |  |  |  | credit amount for the named budget |
| `--approval` | строка |  |  |  | explicit user approval evidence |
| `--cap` | число |  |  |  | ledger credit ceiling |
| `--note` | строка |  |  |  | evidence or explanation for this operation |
| `--allow-raise` | флаг |  |  |  | raise the ledger cap only after explicit user consent |
| `--json` | флаг |  |  |  | print structured JSON |

### `vif.py render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--timeline` | строка | да |  |  | timeline.json (edit it, then render again) |
| `--dest` | строка |  |  |  | render dir (default: the timeline's folder) |

### `vif.py timeline`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--template` | строка | да |  | `talking_presenter`, `montage`, `chat`, `text_motion`, `living_static` | render template ID |
| `--inputs` | строка | да |  |  | inputs JSON (clips/voice/stills/backdrop/static, script, words, hook, cta, labels, id) |
| `--dest` | строка | да |  |  | local destination directory or file |

### `vif.py qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--render` | строка | да |  |  | render dir with timeline.json and <id>.mp4 |
| `--asr` | флаг |  |  |  | run local ASR (faster-whisper via uv) on the rendered file |
| `--review` | строка |  |  |  | hash-bound human review JSON; missing view stays UNVERIFIED |

### `vif.py asr`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--media` | строка | да |  |  | local media file |
| `--dest` | строка | да |  |  | local destination directory or file |

### `vif.py package`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--renders` | строка | да |  |  | comma-separated render dirs |
| `--dest` | строка | да |  |  | local destination directory or file |
| `--title` | строка | да |  |  | package or asset title |
| `--statics` | строка |  |  |  | comma-separated static image files |

### `vif.py assemble`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--output` | строка |  |  |  | comma-separated output ids (default: all of the batch) |

### `vif.py preflight`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--batch` | строка | да |  |  | batch directory |
| `--phase` | строка |  |  |  | experiment phase label |
| `--outputs` | строка |  |  |  | comma-separated output IDs |
| `--fixtures` | строка |  |  |  | optional historical fixture manifest; preview only |

### `vif.py models`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py model-plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | local JSON request |

### `vif.py video-prompt`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | local JSON request |
| `--model` | строка | да |  | `kling3_0`, `kling3_0_turbo`, `kling_o3_image_reference`, `kling_o3_flf`, `kling_video_edit`, `kling3_0_motion_control`, `seedance_2_0`, `seedance_2_5`, `seedance1_5`, `gemini_omni_flash_1_1`, `gemini_omni`, `veo3_1`, `veo3_1_lite`, `wan2_7`, `wan3_0`, `minimax_h3`, `sync_so`, `voice_change`, `dubbing`, `cinematic_studio_video_4_0`, `nano_banana_pro`, `nano_banana_2`, `nano_banana_2_lite`, `gpt_image_2`, `gpt_image_2_5`, `seedream_v4_5`, `seedream_v5_pro`, `seedream_v5_lite`, `soul_2`, `soul_cinematic`, `recraft_v4_1`, `flux_kontext`, `flux_2`, `3d_jutsu_angles`, `outpaint`, `image_background_remover`, `kling_omni_image`, `grok_image_2_0`, `ideogram_4_5` | explicit Higgsfield model |
| `--media-file` | строка |  |  |  | JSON mapping of actual local media; required for a complete preflight |

### `vif.py image-edit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--model` | строка | да |  | `kling3_0`, `kling3_0_turbo`, `kling_o3_image_reference`, `kling_o3_flf`, `kling_video_edit`, `kling3_0_motion_control`, `seedance_2_0`, `seedance_2_5`, `seedance1_5`, `gemini_omni_flash_1_1`, `gemini_omni`, `veo3_1`, `veo3_1_lite`, `wan2_7`, `wan3_0`, `minimax_h3`, `sync_so`, `voice_change`, `dubbing`, `cinematic_studio_video_4_0`, `nano_banana_pro`, `nano_banana_2`, `nano_banana_2_lite`, `gpt_image_2`, `gpt_image_2_5`, `seedream_v4_5`, `seedream_v5_pro`, `seedream_v5_lite`, `soul_2`, `soul_cinematic`, `recraft_v4_1`, `flux_kontext`, `flux_2`, `3d_jutsu_angles`, `outpaint`, `image_background_remover`, `kling_omni_image`, `grok_image_2_0`, `ideogram_4_5` | explicit Higgsfield model |
| `--request-review` | строка |  |  |  | human review JSON copied from request-preview.json; exact payload, SHA and roles |
| `--target-ratio` | строка |  |  |  | explicit output ratio from captured model schema |
| `--from` | строка | да |  |  | approved static ID |
| `--source-out` | строка |  | `factory/out` |  | approved static output root |
| `--source-state` | строка |  | `factory/state` |  | approved static state root |
| `--instruction` | строка | да |  |  | one local change; copy stays frozen |
| `--style-file` | строка |  |  |  | second local image, style only |

### `vif.py prompt-test`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | local JSON request |

### `vif.py revision-set`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | local JSON request |

### `vif.py physical-hook`

Подкоманды: `physical-hook start`, `physical-hook lock`, `physical-hook keyframe`, `physical-hook qc`, `physical-hook video`, `physical-hook video-qc`, `physical-hook revise`, `physical-hook audit`, `physical-hook concat`, `physical-hook reveal`

Без аргументов.

### `vif.py physical-hook start`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--angle` | строка |  |  |  | bank angle |

### `vif.py physical-hook lock`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--angle` | строка | да |  |  | bank angle |
| `--hook` | строка | да |  |  | approved bank hook ID |
| `--system` | строка | да |  | `soap_cut`, `sand_slice`, `clay_slice`, `foam_compress`, `paper_press`, `wax_press`, `ice_press`, `elastic_pull` | physical system |
| `--model` | строка |  | `seedance_2_0` | `seedance_2_0`, `kling3_0`, `gemini_omni_flash_1_1`, `veo3_1` | target video model |
| `--duration` | целое |  | `6` |  | clip length in whole seconds, 3 at least; Seedance 2.0 schema is 4..15 |

### `vif.py physical-hook keyframe`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--model` | строка |  | `chatgpt_imagegen` | `chatgpt_imagegen`, `nano_banana_2`, `nano_banana_pro`, `gpt_image_2` | explicit image route; ChatGPT is 0 credits |

### `vif.py physical-hook qc`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--image` | строка | да |  |  | actual generated keyframe |

### `vif.py physical-hook video`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--image` | строка | да |  |  | actual generated keyframe |
| `--qc` | строка | да |  |  | hash-bound QC JSON |
| `--request-review` | строка |  |  |  | human review JSON for exact request-preview.json payload, media SHA and roles |

### `vif.py physical-hook video-qc`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--video` | строка | да |  |  | completed local video for frame-based critique |

### `vif.py physical-hook revise`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--defect` | список | да |  |  | observed defect, max three |
| `--keep` | список | да |  |  | successful element to preserve |

### `vif.py physical-hook audit`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked concept JSON |
| `--prompt-file` | строка |  |  |  | image prompt that was actually sent; without it the image-prompt rules have no evidence |
| `--image` | строка |  |  |  | actual keyframe; binds the QC to its pixels by SHA-256 |
| `--qc` | строка |  |  |  | actual-frame QC JSON |
| `--request` | строка |  |  |  | video batch.json or request-preview.json actually planned or sent |
| `--video-qc` | строка |  |  |  | finished-video QC JSON |
| `--video` | строка |  |  |  | finished local video; binds the video QC by SHA-256, probed for sound and length |

### `vif.py physical-hook concat`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--video` | список | да |  |  | local clip in playback order; repeat for multiple parts |
| `--ending` | строка | да |  |  | approved ending static ID |
| `--source-out` | строка |  | `factory/out` |  | static output root |
| `--source-state` | строка |  | `factory/state` |  | static state root |

### `vif.py physical-hook reveal`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--regions` | строка | да |  |  | JSON with normalized text/logo boxes |
| `--duration` | число |  | `3` |  | reveal plus final hold, seconds |
| `--ending` | строка | да |  |  | approved ending static ID |
| `--source-out` | строка |  | `factory/out` |  | static output root |
| `--source-state` | строка |  | `factory/state` |  | static state root |

### `vif.py avatar`

Подкоманды: `avatar draft`, `avatar select-speaker`, `avatar approve`, `avatar stage`, `avatar pip`, `avatar quiz`

Без аргументов.

### `vif.py avatar draft`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--setting` | строка |  |  | `podcast`, `stage`, `interview`, `workspace` | visual set only; professions, credentials and testimonials are forbidden |
| `--angle` | строка | да |  |  | bank angle |
| `--speaker` | строка |  | `not sure` |  | speaker profile or not sure |
| `--brief` | строка |  |  |  | answers to the nine avatar questions |

### `vif.py avatar select-speaker`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--file` | строка | да |  |  | script draft/approved JSON or quiz answers |
| `--speaker` | целое | да |  | `0`, `1`, `2` | profile index; writes a draft only after selection |

### `vif.py avatar approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--file` | строка | да |  |  | script draft/approved JSON or quiz answers |
| `--evidence` | строка | да |  |  | Max approval words |
| `--speaker` | целое |  |  |  | selected speaker index |
| `--cta` | целое |  |  |  | selected CTA index, 0..2 |

### `vif.py avatar stage`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--file` | строка | да |  |  | script draft/approved JSON or quiz answers |
| `--operation` | строка | да |  | `angles`, `lipsync`, `voice_change`, `dubbing` | HF stage |
| `--model` | строка |  |  |  | explicit alternate model |
| `--image` | строка |  |  |  | local image |
| `--audio` | строка |  |  |  | local audio |
| `--video` | строка |  |  |  | local video |
| `--request-review` | строка |  |  |  | Max's exact review of the previewed request (request-preview.json + reviewed_by/evidence) |

### `vif.py avatar pip`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--file` | строка | да |  |  | script draft/approved JSON or quiz answers |
| `--avatar` | строка | да |  |  | local avatar video |
| `--broll` | строка | да |  |  | local B-roll video |

### `vif.py avatar quiz`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save JSON output |
| `--file` | строка |  |  |  | script draft/approved JSON or quiz answers |

### `vif.py emotion-hook`

Подкоманды: `emotion-hook start`, `emotion-hook lock`, `emotion-hook keyframe`, `emotion-hook qc`, `emotion-hook video`, `emotion-hook video-qc`, `emotion-hook caption`, `emotion-hook verdict`, `emotion-hook export`

Без аргументов.

### `vif.py emotion-hook start`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--angle` | строка | да |  |  | product angle: spam_calls, scammers, data_brokers, identity_theft, leaks, fake_sites |

### `vif.py emotion-hook lock`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--angle` | строка | да |  |  | product angle: spam_calls, scammers, data_brokers, identity_theft, leaks, fake_sites |
| `--emotion` | строка | да |  |  | crying, anger, breakdown, relief_laugh or joy (as the angle allows) |
| `--perspective` | строка | да |  | `first_person`, `third_person` | who films: the hero or an observer |
| `--speech` | строка | да |  | `none`, `speech` | no-speech branch or 1–2 context lines → message → resolution |
| `--ending` | строка | да |  | `calm`, `decision`, `contrast` | final point |
| `--model` | строка |  | `seedance_2_0` | `seedance_2_0`, `kling3_0`, `gemini_omni_flash_1_1`, `veo3_1`, `kling_o3_image_reference` | target video model |
| `--duration` | целое |  | `10` |  | seconds: 8, 10, 12 or 15 within the model limits |
| `--context` | строка |  |  |  | speech: 1–2 bank hook IDs without 'free', comma-separated |
| `--message` | строка |  |  |  | speech: one bank hook ID without 'free', the main message |
| `--resolution` | строка |  |  |  | speech: one exact bank CTA |
| `--caption` | строка |  |  |  | optional one-line caption: a bank hook ID of 3–12 words without 'free' |
| `--shots` | строка |  | `single` | `single`, `auto`, `custom` | Kling: single take, auto (Scene tags in one prompt, kling3_0) or custom (multi_prompt, kling_o3_image_reference) |

### `vif.py emotion-hook keyframe`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |

### `vif.py emotion-hook qc`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--image` | строка | да |  |  | actual generated first frame |

### `vif.py emotion-hook video`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--image` | строка | да |  |  | actual generated first frame |
| `--qc` | строка | да |  |  | hash-bound QC JSON |
| `--request-review` | строка |  |  |  | human review JSON for the exact request-preview.json payload |
| `--elements` | строка |  |  |  | Kling Omni: 1–4 photos of the same hero (comma-separated) as identity references |

### `vif.py emotion-hook video-qc`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--video` | строка | да |  |  | completed local video (caption: the clip that passed video QC; verdict: the final clip) |

### `vif.py emotion-hook caption`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--video` | строка | да |  |  | completed local video (caption: the clip that passed video QC; verdict: the final clip) |
| `--qc` | строка | да |  |  | the passing video QC JSON of the source clip |

### `vif.py emotion-hook verdict`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--video` | строка | да |  |  | completed local video (caption: the clip that passed video QC; verdict: the final clip) |
| `--qc` | строка | да |  |  | the passing video QC JSON of the source clip |
| `--caption-qc` | строка |  |  |  | saved caption result (caption --save) or its QC, when the card has a caption |
| `--value` | строка | да |  | `approve`, `reject`, `rework` | human verdict |
| `--reviewer` | строка | да |  |  | human reviewer, never an agent |
| `--reason` | строка |  |  |  | what the human saw |

### `vif.py emotion-hook export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--save` | строка |  |  |  | save local JSON result |
| `--file` | строка | да |  |  | locked card JSON |
| `--video` | строка | да |  |  | completed local video (caption: the clip that passed video QC; verdict: the final clip) |

### `vif.py voice-video`

Подкоманды: `voice-video voice`, `voice-video recipes`, `voice-video plan`, `voice-video sheet`

Без аргументов.

### `vif.py voice-video voice`

Подкоманды: `voice-video voice add`, `voice-video voice list`

Без аргументов.

### `vif.py voice-video voice add`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | audio file of the take (mp3/wav) |
| `--name` | строка | да |  |  | take name, e.g. "Old Man short" |
| `--transcript` | строка | да |  |  | exact spoken text of the take |
| `--reviewer` | строка | да |  | `max` | only Max approves a voice |
| `--evidence` | строка | да |  |  | Max's words approving this voice |
| `--source` | строка |  | `elevenlabs` |  | where the take was made |

### `vif.py voice-video voice list`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py voice-video recipes`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py voice-video plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--recipe` | строка | да |  | `asmr`, `emotion`, `presenter` | presenter, emotion or asmr |
| `--image` | строка | да |  |  | first frame (local PNG/JPG) |
| `--voice` | строка |  |  |  | registered voice take name (presenter/emotion) |
| `--note` | строка |  |  |  | English acting/action note for this video |
| `--hook` | строка |  |  |  | asmr: exact bank hook printed on the object in the first frame |
| `--duration` | целое |  |  |  | seconds; for voiced recipes it must equal the take length |
| `--request-review` | строка |  |  |  | Max's exact review of request-preview.json (reviewed_by/evidence) |

### `vif.py voice-video sheet`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | finished MP4 |
| `--dest` | строка |  |  |  | output JPG (default next to the video) |

### `vif.py ugc-story`

Подкоманды: `ugc-story reference-plan`, `ugc-story reference-status`, `ugc-story reference-qa`, `ugc-story reference-approve`, `ugc-story reference-derive`, `ugc-story reference-batch`, `ugc-story reference-export`, `ugc-story post-start`, `ugc-story post-stems`, `ugc-story post-voice`, `ugc-story post-translate-export`, `ugc-story post-translate-import`, `ugc-story post-music`, `ugc-story post-subtitles`, `ugc-story examples`, `ugc-story interview`, `ugc-story plan`, `ugc-story package`, `ugc-story assemble`, `ugc-story video-qa`

Без аргументов.

### `vif.py ugc-story reference-plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |
| `--model` | строка |  | `chatgpt_imagegen` | `chatgpt_imagegen`, `nano_banana_pro` | subscription 0 credits; paid alternative still needs review, quote and consent |

### `vif.py ugc-story reference-status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |

### `vif.py ugc-story reference-qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |
| `--node` | строка | да |  |  | exact dependency node ID |
| `--image` | строка | да |  |  | real local image |
| `--facts` | строка | да |  |  | JSON {sha256,facts}; enum observations only |
| `--panels` | строка |  |  |  | explicit six-panel pixel boxes; otherwise use builder layout |

### `vif.py ugc-story reference-approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка | да |  |  | approved assets JSON; missing file starts an empty set |
| `--node` | строка | да |  |  | exact dependency node ID |
| `--image` | строка | да |  |  | real local image |
| `--qa` | строка | да |  |  | PASS artifact from reference-qa |
| `--decision` | строка | да |  |  | human SHA decision JSON; not technical PASS |

### `vif.py ugc-story reference-derive`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |
| `--node` | строка | да |  |  | exact dependency node ID |
| `--dest` | строка | да |  |  | local manifest JSON / cropped PNG output |

### `vif.py ugc-story reference-batch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |
| `--node` | строка | да |  |  | exact dependency node ID |

### `vif.py ugc-story reference-export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |
| `--assets` | строка |  |  |  | approved assets JSON; missing file starts an empty set |
| `--dest` | строка | да |  |  | local manifest JSON / cropped PNG output |

### `vif.py ugc-story post-start`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-stems`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-voice`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-translate-export`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-translate-import`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-music`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story post-subtitles`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story examples`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | story-card / reference-plan / assembly / post session JSON |
| `--spec` | строка |  |  |  | exact operation JSON; UTF-8 including Windows BOM |

### `vif.py ugc-story interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | session JSON / story-card.json / production.json |
| `--answers` | строка |  |  |  | JSON containing any Q1–Q8 answers, including answers ahead |

### `vif.py ugc-story plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--brief` | строка | да |  |  | complete Q1–Q8 JSON brief; no repeated interview |

### `vif.py ugc-story package`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | session JSON / story-card.json / production.json |
| `--manifest` | строка | да |  |  | approved image manifest v1 with SHA and content QA artifacts |
| `--reviews` | строка |  |  |  | clip ID to exact request-preview review from Max; never amount consent |

### `vif.py ugc-story assemble`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | session JSON / story-card.json / production.json |
| `--clips` | строка | да |  |  | ordered clip paths, SHA, duration and human speech/visual QA |
| `--model` | строка | да |  |  | select one model branch of the production pack |
| `--render` | флаг |  |  |  | local deterministic render with existing vif_edit (requires ffmpeg) |

### `vif.py ugc-story video-qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | session JSON / story-card.json / production.json |
| `--clips` | строка | да |  |  | ordered clip paths, SHA, duration and human speech/visual QA |

### `vif.py broll`

Подкоманды: `broll interview`, `broll brief`, `broll plan`, `broll check`, `broll revise`, `broll compile`, `broll reference-plan`, `broll bible-approve`, `broll reference-qa`, `broll reference-approve`, `broll reference-batch`, `broll request`, `broll clip-qa`, `broll register`

Без аргументов.

### `vif.py broll interview`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll brief`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll revise`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll compile`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll reference-plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll bible-approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll reference-qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll reference-approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll reference-batch`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll request`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll clip-qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py broll register`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка |  |  |  | input brief / plan / reference plan / QA JSON |
| `--spec` | строка |  |  |  | additional JSON: references, observations or exact human decision |
| `--save` | строка |  |  |  | save result JSON; request also prepares the ordinary VIF batch |
| `--report` | строка |  |  |  | save human A–L Markdown report (plan/compile) |
| `--answer` | строка |  |  |  | interview answer; WAIT, START or GO controls planning only |
| `--node` | строка |  |  |  | reference dependency node ID |
| `--image` | строка |  |  |  | actual local keyframe PNG |
| `--shot` | строка |  |  |  | selected shot ID for request |
| `--id` | строка |  |  |  | new wall-text background registry ID |
| `--by` | строка |  |  | `max` | Max only, after his exact clip SHA decision |
| `--evidence` | строка |  |  |  | Max words approving this exact clip |

### `vif.py podcast`

Подкоманды: `podcast capabilities`, `podcast plan`, `podcast show`, `podcast script-approve`, `podcast assets`, `podcast package`, `podcast frames`, `podcast lint`, `podcast last-frame`, `podcast voices`, `podcast animatic`, `podcast assemble`, `podcast qa`, `podcast sheet`

Без аргументов.

### `vif.py podcast capabilities`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py podcast plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--brief` | строка | да |  |  | brief JSON file path |

### `vif.py podcast show`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan JSON file path |

### `vif.py podcast script-approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--brief` | строка | да |  |  | brief JSON file |
| `--reviewer` | строка | да |  | `max` | who approved the lines |
| `--evidence` | строка | да |  |  | Max's actual words |

### `vif.py podcast assets`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--dest` | строка | да |  |  | assets JSON file to write |
| `--frame` | список | да |  |  | name=path, repeat for each frame |
| `--origin` | строка | да |  |  | own:… where the frame came from |
| `--reviewer` | строка | да |  | `max`, `human` | who looked at the frames |
| `--evidence` | строка | да |  |  | words of the person who looked |

### `vif.py podcast package`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan.json |
| `--assets` | строка | да |  |  | assets JSON file |
| `--reviews` | строка |  |  |  | clip id to the exact request-preview review from Max |

### `vif.py podcast frames`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--file` | строка | да |  |  | plan.json |
| `--batch-id` | строка | да |  |  | like BS-20261104-50 |
| `--reviewer` | строка | да |  | `max`, `human` | who asked for the frames |
| `--evidence` | строка | да |  |  | words of that person |
| `--names` | строка |  |  |  | comma list: location,master,cam_A,cam_B |
| `--batches` | строка |  | `out` |  | folder for the batch |

### `vif.py podcast lint`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--file` | строка | да |  |  | plan.json |

### `vif.py podcast last-frame`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--clip` | строка | да |  |  | clip mp4 |
| `--dest` | строка | да |  |  | png file to write |

### `vif.py podcast voices`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan.json path |
| `--voice-a` | строка |  |  |  | voice ID for speaker A |
| `--voice-b` | строка |  |  |  | voice ID for speaker B |

### `vif.py podcast animatic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan.json path |
| `--frames` | строка | да |  |  | frames JSON (cam_A/cam_B paths) |
| `--voices` | строка | да |  |  | voices.json path |
| `--hook` | строка | да |  |  | hook overlay text |
| `--cta` | строка |  |  |  | CTA overlay text |

### `vif.py podcast assemble`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | plan.json path |
| `--clips` | строка | да |  |  | clips JSON path |
| `--hook` | строка | да |  |  | hook overlay text |
| `--cta` | строка |  |  |  | CTA overlay text |
| `--screen` | строка |  |  |  | product screen image path |

### `vif.py podcast qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | assembly.json path |
| `--plan` | строка | да |  |  | plan.json path |

### `vif.py podcast sheet`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | video path |
| `--dest` | строка | да |  |  | output image path |

### `vif.py vcopy`

Подкоманды: `vcopy new`, `vcopy check`, `vcopy animatic`, `vcopy compare`, `vcopy brief`, `vcopy assemble`, `vcopy status`, `vcopy text`

Без аргументов.

### `vif.py vcopy new`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | id проекта vcopy |
| `--card` | строка | да |  |  | id карточки образца (reference card) |

### `vif.py vcopy check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |

### `vif.py vcopy animatic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |

### `vif.py vcopy compare`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |
| `--video` | строка | да |  |  | наш готовый mp4 |

### `vif.py vcopy brief`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |
| `--dest` | строка |  | `brief.json` |  | куда писать brief.json |

### `vif.py vcopy assemble`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |
| `--clips` | строка | да |  |  | clips JSON: список {number, path} |

### `vif.py vcopy status`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state` |  | registry and journal state root |
| `<id>` | строка | да |  |  | имя проекта vcopy |

### `vif.py vcopy text`

Подкоманды: `vcopy text render`, `vcopy text qa`

Без аргументов.

### `vif.py vcopy text render`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--spec` | строка | да |  |  | путь к spec.json |

### `vif.py vcopy text qa`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--file` | строка | да |  |  | путь к result.json |

### `vif.py rescue`

Подкоманды: `rescue tools`, `rescue diagnose`, `rescue plan`, `rescue extract`, `rescue clean`, `rescue mux`, `rescue check`

Без аргументов.

### `vif.py rescue tools`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--problem` | строка |  |  |  | filter by problem type |

### `vif.py rescue diagnose`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | path to video file |
| `--script` | строка |  |  |  | path to script text file |
| `--lips` | строка |  |  | `bad`, `ok` | a human watched the lips: bad = lips do not match the speech |
| `--occluded` | строка |  |  | `yes`, `no` | a human watched: the face is covered by hands or objects while speaking |
| `--asr` | строка |  |  |  | path to existing ASR JSON (skip running ASR) |
| `--save` | строка |  |  |  | save report to file |

### `vif.py rescue plan`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--problem` | строка | да |  | `lipsync`, `clean`, `sound`, `voice`, `translate`, `extract` | problem to fix |
| `--video` | строка | да |  |  | path to video file |
| `--diagnosis` | строка |  |  |  | path to diagnosis JSON |
| `--audio` | строка |  |  |  | approved voice audio file (for lipsync) |
| `--voice-id` | строка |  |  |  | voice ID (for voice change) |
| `--language` | строка |  |  |  | target language code (for translate) |
| `--music` | строка |  |  |  | music file (for sound) |
| `--save` | строка |  |  |  | save plan to file |

### `vif.py rescue extract`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | path to video file |
| `--dest` | строка | да |  |  | output WAV path |

### `vif.py rescue clean`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | path to video file |
| `--dest` | строка | да |  |  | output video path |

### `vif.py rescue mux`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--video` | строка | да |  |  | path to video file |
| `--dest` | строка | да |  |  | output video path |
| `--audio` | строка |  |  |  | replacement audio file |
| `--music` | строка |  |  |  | music file to mix |
| `--music-db` | число |  | `-18` |  | music gain in dB (default -18) |
| `--draft` | флаг |  |  |  | allow a prototype_only registry track (a draft, never a finished video) |

### `vif.py rescue check`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--before` | строка | да |  |  | original video path |
| `--after` | строка | да |  |  | result video path |
| `--script` | строка |  |  |  | approved script text file |
| `--allow-length` | флаг |  |  |  | skip length check |

### `vif.py mascot-story`

Подкоманды: `mascot-story dna`, `mascot-story scripts`, `mascot-story approve`, `mascot-story storyboard`, `mascot-story animatic`

Без аргументов.

### `vif.py mascot-story dna`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py mascot-story scripts`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |

### `vif.py mascot-story approve`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--id` | строка | да |  |  | script ID, e.g. A |
| `--reviewer` | строка | да |  |  | Max (a human), never an agent |
| `--evidence` | строка | да |  |  | the human words approving this exact script |

### `vif.py mascot-story storyboard`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--id` | строка | да |  |  | script ID, e.g. A |
| `--model` | строка |  |  | `kling3_0`, `seedance_2_5`, `minimax_h3` | video model (default kling3_0) |
| `--draft` | флаг |  |  |  | preview a storyboard of a draft script (not for production) |

### `vif.py mascot-story animatic`

| Аргумент | Тип | Обязателен | По умолчанию | Значения | Пояснение из кода |
|---|---|---|---|---|---|
| `--out` | строка |  | `factory/out-vif` |  | output root for planned batches and local artifacts |
| `--state` | строка |  | `factory/state-vif` |  | registry and journal state root |
| `--id` | строка | да |  |  | script ID, e.g. A |
| `--dest` | строка | да |  |  | output folder for the free animatic |
