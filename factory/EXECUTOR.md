# EXECUTOR — протокол исполнителя батча через Higgsfield MCP (Claude Code, `/nx-factory`; Hermes использует `gen`, Codex — офлайн-критик без денег)

**40b Fix-3, область этой staging-копии:** новые генерации выполняются только через `gen` / `vif.py submit`
и общий финальный шлюз `provider_request.validate`. Прямой ручной вызов MCP не проходит этот код и не является
проверенным маршрутом Fix-3. Описанная ниже отправка через `generate_image_batch` — исторический протокол;
её нельзя использовать для обхода шлюза. `jobs --attempt` ведёт журнал, но не одобряет payload и не разрешает отправку.
Чтение и слияние ответов уже существующих заданий сохраняются для восстановления.

> Протокол исполнителя статики через Higgsfield MCP (Claude). Общая картина, путь через CLI (`gen`) и восстановление — [docs/statics.md](docs/statics.md) §7–9,
> деньги — [docs/money-and-safety.md](docs/money-and-safety.md). Код 5 у `credits` бывает и при неизвестных исходах отправки, не только при лишних списаниях.

Один протокол для первого прогона и для возобновления. Все команды — из корня `nexpanse`, батч = `factory/out/<batch>`.

## 0. Развилка
`python factory/factory.py status --batch factory/out/<batch>` — если батч уже трогали (обрыв сессии, `/nx-factory resume`), команда сама скажет, что делать:
`next: register the attempt … --attempt …` → шаг 1; `next: jobs_wait […]` → шаг 2; `unknown outcome …` → шаг 3; `BLOCKED` → шаг 3b; `all terminal` → шаг 5 (`results` → `ingest`), затем шаг 4 (сверка кредитов).
Старые батчи без `jobs.json` статус читает из реестра/`results.json` и не считает их неотправленными.

## 1. Отправка (группы ≤ 12 индексов)
1. **До вызова сервиса:** `python factory/factory.py jobs --batch factory/out/<batch> --attempt 0,1,2,…` — индексы помечаются `submitting`, команда печатает **id попытки** (`a1`, `a2`…).
   Если сессия оборвётся до записи ответа, они останутся «неизвестный исход» и не будут отправлены повторно (деньги не удваиваются).
2. `generate_image_batch` с `requests = [{index, params: {model, prompt, aspect_ratio: ratio, **params}}]` ровно для этих индексов.
3. **Сразу** сохранить сырой JSON-ответ в файл (`factory/out/<batch>/raw-<k>.json`) и слить **с привязкой к попытке**:
   `python factory/factory.py jobs --batch factory/out/<batch> --merge-file factory/out/<batch>/raw-<k>.json --for-attempt a<N>`.
   Ответ другой (уже закрытой) попытки журнал отбрасывает как `stale` (исключение — завершение уже известного job той же попытки); ответ на отправку без `--for-attempt` CLI отвергает целиком (код 3). Ответы `jobs_wait` сливаются без `--for-attempt`.
   `submission_failed` «Out of credits…» при живом балансе — наблюдение 02.10: лимит параллельных заявок (job не создан): подождать ~60 с и повторить шаг 1 только для индексов из `next: … --attempt`. Это не общее правило для любых отказов и не про 429 (429 = неизвестный исход). Лимиты «20 раундов ожидания», «~60 с» — процедура агента, кодом не держатся.

## 2. Ожидание
`jobs_wait` по списку из `next: jobs_wait [...]` (timeout 15 с), каждый ответ — в файл и `jobs --merge-file`, пока `status` не скажет `all terminal`.
**Пределы:** не больше 20 раундов `jobs_wait` на батч (≈ 5 минут); после этого остановиться, оставить задания в журнале как есть и сообщить «stalled: <индексы>» — следующий `status` их снова предложит ждать. Попыток отправки на индекс — не больше 3 (журнал сам отказывает `exhausted`), пауза между попытками 60 с; `submission_failed` с другой причиной, чем «Out of credits», — остановиться и сообщить.
**Без присмотра:** автономный исполнитель (мини-ПК, Hermes, ночной прогон) ставит `FACTORY_UNATTENDED=1` — тогда `plan` принимает только хуки из `presets/hooks.json` (ad-hoc `--hook` → код 3). Произвольный текст хука планирует только человек в сессии.

## 3. Неизвестный исход
Индексы из `unknown outcome` не пересылать: посмотреть задания в Higgsfield (`show_generations` / `list_project_assets`), найти job по времени и промпту.
Нашли → записать строку `{index, job_id, status, result_url}` в файл и слить `jobs --merge-file`.
Не нашли → `--release` только когда отсутствие задания **доказано**: в `show_generations` за окно попытки (время из `jobs.json → attempts.at`) видны все задания и ни одно не совпадает с промптом/индексом; «не нашёл с первого взгляда» — не основание.
`python factory/factory.py jobs --batch factory/out/<batch> --release <индексы> --note "что именно проверено"` записывает решение и открывает новую попытку; при любых следах job в реестре/`results.json` отказ. Без `--release` `results` отдаст индекс как `unknown`, `ingest` запишет его без картинки.

## 3b. Заблокированный индекс (`BLOCKED`)
`status` печатает `BLOCKED (conflicting sources: J vs K)`, когда реестр и `results.json` называют разные job для одного индекса. Это единственный случай,
когда человек решает «какой job настоящий»: открыть оба в Higgsfield (`show_generations`), выбрать и записать решение —
`python factory/factory.py jobs --batch factory/out/<batch> --resolve <индекс> --job <id> --note "что проверено"`. История попыток и конфликтов остаётся в `jobs.json`;
`results.json`/реестр руками не править — после `--resolve` их перепишут `results` и `ingest`.

## 4. Сверка кредитов
После `all terminal`: `transactions` (size 50) → сохранить сырой ответ в `factory/out/<batch>/transactions.json` → `python factory/factory.py credits --batch factory/out/<batch> --transactions factory/out/<batch>/transactions.json`.
Код выхода 5 = `ambiguous` (списаний нашей модели в окне больше, чем наших заданий). Аккаунт общий (на нём тратят и другие агенты/люди), а в выписке нет id заданий: сверка — **предположительная**, по модели внутри окна батча. `confirmed` означает лишь «число списаний нашей модели в окне совпало с числом наших заданий»; при лишних списаниях — `ambiguous`; неполная страница выписки даёт `unmatched`. Цены в `presets/models.json` менять только по повторяющейся `delta` на нескольких батчах, не по одной.

## 5. Результаты → реестр → галерея
`python factory/factory.py results --batch factory/out/<batch>` → `results.json` из журнала (руками не писать) →
`ingest` → `gallery` → `csv`. Галерея: `factory/out/<batch>/gallery.html`; индекс всех батчей: `factory/out/index.html`.

После ingest выполнить `python factory/factory.py textcheck --batch factory/out/<batch>` (скачанные изображения уже проверяются автоматически; `--force` повторяет OCR). `text_check.status == fail` блокирует approved.txt и даёт `text_fail` в csv; `unavailable` не блокирует. Для брака текста или `image_error`: `python factory/factory.py redo --batch factory/out/<batch> [--model alt] [--ids …]` создаёт новый батч только из бракованных items, сохраняя промпт и parent_id/redo_reason; дальше обычная проверка кредитов и новый журнал, без пересылки заданий исходного батча.

## Правила журнала (`jobs.json`)
Попытка разрешена только там, где ничего не говорит о существующем job: нет записи и нет следов в `results.json`/реестре, либо внутри попытки пришёл `submission_failed`.
`unknown`, ожидание, терминальный статус, `BLOCKED` → отказ (код 3). Терминальный статус никогда не меняется позже, с job или без. Ответы делятся на три класса: **непривязанный** `submission_failed` (без `--for-attempt`) — CLI отклоняет файл целиком (код 3); **устаревший** (`stale`) — ответ закрытой попытки, игнорируется; **конфликтующий** — противоречит записанному job/исходу, пишется в `conflicts`, запись не меняется;
один job принадлежит одному индексу, спорный job больше никуда не назначается (`disputed_jobs`); конфликты лежат в `jobs.json → conflicts`.
Старые батчи без журнала: `status` читает `results.json` + реестр, незавершённый job из них восстанавливается как ожидание, противоречие источников = `unknown`.
`jobs`, `results`, `ingest` — под блокировкой батча (`.lock` в папке батча, средствами ОС).

## Деньги
Цены (`presets/models.json`, по выписке `transactions` 02.10.2026): nano_banana_pro 1k — 2 кредита; gpt_image_2_5 1k high — 1.5 (get_cost показывает 0.5 за medium, не верить). `est_credits` батча = сумма по items.
Запуск `/nx-factory` = согласие на кредиты этого батча (решение Max 02.10.2026); возобновление ничего не пересылает без подсказки `status`.
Прямой API Higgsfield (`executors/higgsfield_api.py`) — заглушка до появления ключа `HF_API_KEY`/`HF_API_SECRET`.

## Маршрут ChatGPT через codex (05.10.2026)

Только батч, целиком спланированный с chatgpt: это static_default для новых статик, включая grid; явный `--model chatgpt` тоже доступен. После решения Max: `python factory/factory.py gen --batch <dir> --confirm-images N`; N — новые отправляемые индексы. Не передавать confirm-credits, не запускать unattended, не смешивать модели. Exact prompt UTF-8, ASCII verbatim instruction, stdin DEVNULL, timeout 600 с/item, durable journal до каждого вызова. Native PNG и результат идут через штатный ingest/textcheck/album/verdict/export. Низкое разрешение отмечается, ffmpeg даёт дополнительную Lanczos export-копию.

Unknown → status/jobs, не пересылать. Выполненная exec-команда python с image_gen.py или запись output/imagegen/ → failure api_fallback_refused; чтение документации и упоминания API-key/image_gen.py допустимы; никакого CLI/API fallback. FACTORY_CODEX_BIN задаёт бинарник; __disabled__ запрещает любые реальные вызовы при тестах. Цена grid из get_cost 05.10.2026 — 6,5; подтвердить `credits --transactions` после первого реального Higgsfield grid-батча.
