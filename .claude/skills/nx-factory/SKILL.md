---
name: nx-factory
description: Контент-завод по статике PersProtect — один прогон от пресетов до галереи: план промптов → генерация в Higgsfield (MCP) → реестр → галерея для вердиктов CP → csv для книги CP. Запускать командой /nx-factory [направление|--spread] [N], когда просят «сгенерить статики», «прогнать завод», «новый батч креативов».
---

# /nx-factory — прогон контент-завода (статика)

Роль человека: одна строка запуска и вердикты в галерее. Всё остальное делает скилл.
Аргументы: `/nx-factory` (= `--spread --n 12`), `/nx-factory spam_calls 6`, `/nx-factory scammers chat_screenshot 4`, `/nx-factory --spread 24`.

Перед статикой прочитай `docs/static-checklist.md`: метод, что должно быть на картинке, призывы и обещания.

Если просят статику от образца («возьми этот концепт и покрой направления») — маршрут `factory/docs/statics.md`, раздел «Статика от формата»: `matrix coverage` → варианты → `matrix multiply` → `gen`.

## Шаги (выполнять подряд, не задавать вопросов)

0. **Возобновление.** Если ввод — `/nx-factory resume <batch>` (или в `factory/out/` есть батч без `gallery.html`, который просят дожать): план НЕ делать,
   выполнить `python factory/factory.py status --batch factory/out/<batch>` и идти по его подсказкам (шаги 3–5), протокол — `factory/EXECUTOR.md`.
1. **План — всегда один батч.** Таблица команд (N по умолчанию 12 для всей матрицы, 6 для направления, 4 для направления+формата):

   | Ввод | Команда |
   |---|---|
   | `/nx-factory` или `/nx-factory --spread N` | `python factory/factory.py plan --spread --n N` |
   | `/nx-factory pack options C01` | `python factory/factory.py pack options C01 --json` — меню осей, база, допустимые ids/русские подписи, платная новая картинка |
   | `/nx-factory pack C01 [--vary ось \| --mix hook,scene,formula] [--change …]` | `python factory/factory.py pack --concept C01 --size 4 [--vary … \| --mix …] [--change …]` — один batch, база + 3 однофакторные вариации; default mix печатается |
   | `/nx-factory gen <batch> --confirm-credits N` | `python factory/factory.py gen --batch factory/out/<batch> --confirm-credits N` — для Hermes CLI; только после кнопки Max, N = ceil(est_credits); стандартный jobs.json, wait/results/ingest/textcheck; unknown не пересылать |
   | `/nx-factory album <batch>` | `python factory/factory.py album --batch factory/out/<batch> --json` — ordered items с абсолютными PNG/короткой подписью и отдельные blocked |
   | `/nx-factory verdict <batch> <id> approve\|reject\|rework [--more "emotion=calm"]` | `python factory/factory.py verdict --batch factory/out/<batch> --id <id> --v <v> [--reason …] [--reviewer max] [--more …]` — к текущему job, approved.txt/gallery; more только для rework, печатает follow-up pack без запуска |
   | `/nx-factory <направление> [N]` | `python factory/factory.py plan --spread --angle <направление> --n N` |
   | `/nx-factory <направление> <формат> [N]` | `python factory/factory.py plan --spread --angle <направление> --format <формат> --n N` |
   | `… --awareness UA\|PA\|SA\|PrA` | добавить `--awareness <уровень>` к команде plan: только хуки этого уровня, подзаголовок и CTA по уровню (досье §6) |
   | `/nx-factory concept C03 [N] [--vary ось] [--change ось=знач]` | `python factory/factory.py plan --concept C03 --n N [--vary hook\|persona\|style\|scene\|emotion\|format\|ratio] [--change …]` — меняется только названная ось |
   | `/nx-factory iterate <id> --change emotion=calm` | `python factory/factory.py iterate --from <id> --change …` — «то же, но …», с parent_id/changed |
   | `/nx-factory textcheck <batch> [--force]` | После ingest: `python factory/factory.py textcheck --batch factory/out/<batch> [--force]`; ingest проверяет скачанное автоматически, `fail` блокирует approved.txt, `unavailable` не блокирует |
   | `/nx-factory redo <batch> [--model alt] [--ids …]` | `python factory/factory.py redo --batch factory/out/<batch> [--model alt] [--ids …]` — новый батч только для text_fail/image_error, тот же промпт; затем обычные шаги кредитов и журнала для нового батча |
   | `/nx-factory concepts C01,C02,C10 [N]` | `python factory/factory.py plan --concepts C01,C02,C10 --vary hook --n N` — N на концепт, один batch и журнал |
   | `/nx-factory plan-file plan.json` | `python factory/factory.py plan --from-file plan.json` — список `{concept, vary, n, change, ratios, label, base}`, один batch; `base` = метка более ранней строки → `changed` / `kind: variation` относительно её первой картинки |
   | `/nx-factory concept C01 --vary <новая ось>` | `python factory/factory.py plan --concept C01 --vary archetype\|text_density\|text_side\|framing\|vibe\|brand --n N [--change …]` — типографика включается для новых осей; явно: `--change brand=on` |

   Очередь: `python factory/factory.py hooks rank --angle <направление>` показывает, что возьмёт планировщик (винер → доказанный → промисинг → сезонный → новые); конкретный хук — `--hook-id H037`.
   Направления: `spam_calls data_brokers identity_theft scammers fake_sites leaks`; форматы: `character_text alert_card chat_screenshot casting_card story_note before_after meme_text ugc_selfie`.
   Персоны, стили, хуки, кадры и модель завод выбирает сам (по пресетам, детерминированно). Код выхода 2 — гардрейл или линтер досье (бренд/число/запрещённое слово в копии; `python factory/factory.py lint --batch …` назовёт правило): сказать и остановиться; 3 — ошибка аргументов: показать stderr.
   Затем `python factory/factory.py show --batch factory/out/<batch>` — вывести таблицу как есть, без пересказа.
2. **Кредиты.** `est_credits` из batch.json; баланс — `mcp__claude_ai_Higgsfield__balance`. Если баланс < est_credits × 2 — остановиться и сказать. Иначе продолжать без вопросов (решение Max 02.10: прогон завода = согласие на кредиты батча).
3. **Генерация с журналом** (группы по ≤12 индексов; полный протокол — `factory/EXECUTOR.md`):
   a. **До вызова:** `python factory/factory.py jobs --batch factory/out/<batch> --attempt <индексы через запятую>` (первый раз — все индексы группы; потом — те, что `status` назовёт в `next: … --attempt`). Запомнить напечатанный id попытки (`a1`, `a2`…).
   b. `mcp__claude_ai_Higgsfield__generate_image_batch` с `requests=[{index, params:{model, prompt, aspect_ratio: ratio, ...params}}]` ровно для этих индексов.
   c. **Сразу** сохранить сырой JSON-ответ (Write) в `factory/out/<batch>/raw-<k>.json` и слить: `python factory/factory.py jobs --batch factory/out/<batch> --merge-file factory/out/<batch>/raw-<k>.json --for-attempt <id из шага a>` (ответы `jobs_wait` — без `--for-attempt`).
      Команда печатает «что дальше»: `next: … --attempt …` → повторить a–c для названных индексов (`submission_failed` «Out of credits…» при живом балансе = лимит параллельных заявок, подождать ~60 с);
      `next: jobs_wait [...]` → `mcp__claude_ai_Higgsfield__jobs_wait` (timeout 15), ответ так же в файл и `jobs --merge-file`, пока не будет `all terminal`,
      но не больше 20 раундов — потом остановиться и сообщить «stalled» с индексами (журнал всё помнит, `/nx-factory resume` продолжит); попыток на индекс ≤ 3 (журнал откажет сам);
      `unknown outcome` → не пересылать: открыть `show_generations` за окно попытки (`jobs.json → attempts.at`); нашли задание с этим промптом — слить строку `{index, job_id, status, result_url}`;
      доказано, что ни одно задание окна не совпадает — `python factory/factory.py jobs --batch factory/out/<batch> --release <индексы> --note "show_generations <окно>: N заданий, ни одно не совпадает"` и дальше по `next: … --attempt`;
      `BLOCKED (conflicting sources: J vs K)` → посмотреть оба job в Higgsfield и записать решение `python factory/factory.py jobs --batch factory/out/<batch> --resolve <индекс> --job <настоящий id> --note "…"` (см. EXECUTOR §3b), затем `results` → `ingest`.
4. **Сверка кредитов.** `mcp__claude_ai_Higgsfield__transactions` (size 50) → ответ в `factory/out/<batch>/transactions.json` (Write) → `python factory/factory.py credits --batch factory/out/<batch> --transactions factory/out/<batch>/transactions.json`; `delta` ≠ 0 — упомянуть в отчёте.
4b. **results.json.** `python factory/factory.py results --batch factory/out/<batch>` — строит results.json из журнала (всё, что не completed/failed, становится `unknown`). Руками results.json не писать.
5. **Реестр и галерея.** `python factory/factory.py ingest --batch factory/out/<batch>` (галерея, индекс и csv пересобираются автоматически; отдельные `gallery`/`csv` — только чтобы пересобрать вручную). Открыть галерею: `start "" "factory\out\<batch>\gallery.html"` (PowerShell: `Start-Process`).
   **Возобновление** (`/nx-factory resume <batch>` или сессия оборвалась): `python factory/factory.py status --batch factory/out/<batch>` и дальше по его подсказкам с шага 3; план заново не делать.
6. **Вердикты (позже, по просьбе):** когда CP пришлёт `verdicts.json` из галереи — `python factory/factory.py verdicts --batch factory/out/<batch> --file <путь>` → `approved.txt` (только готовые: файл проверен, кадр верный, вердикт к текущему job) и `approved-blocked.txt` с причинами; галерея и csv пересобираются сами. Затем `python factory/factory.py export --batch factory/out/<batch> --zip` — папка `export/` с одобренными файлами и `manifest.csv` для Drive/книги CP (загрузка — руками или отдельным «go»).
7. **Отчёт** в 5 строк: batch id, items готово/всего, кредиты, путь к галерее, флаги риска. Ничего не загружать на Drive и в Meta — это следующий шаг по «go».

## Границы
- Только `factory/` и Higgsfield MCP. Никаких мутаций в Meta, Drive, Google Sheets.
- В headless/автономном запуске — `FACTORY_UNATTENDED=1`: планируются только хуки банка, ad-hoc `--hook` отвергается (код 3). Дисклеймера на креативах нет (Max 02.10).
- Не менять пресеты «на лету»; новые хуки — правкой `factory/presets/hooks.json` отдельной задачей.

## Копия образца (волна 56)

Свежие образцы: `python factory.py etalon trends --limit 12 --min-days 30`. Копия статики: `etalon take`, шаблон и промпт основы пишет Claude глазами, `etalon render`, `compare`, `approve`, `render --direction all`. Живая статика: `etalon animate`. Ролик без кредитов: `vif.py vcopy text render`. Подробно: `factory/docs/etalon.md`. Что есть у каждого формата: `python factory.py catalog samples`.
