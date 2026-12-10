# Разработка завода: код, тесты, как вносить изменения

Для агента, которому поручили **изменить** завод (а не просто им пользоваться). Пользоваться — см. [README.md](README.md).

## Карта модулей

Всё — Python 3.11, только stdlib (Pillow не нужен; PNG/JPEG читаются вручную в `imagecheck.py`). Внешние инструменты: Windows OCR
(PowerShell `ocr_windows.ps1`), ffmpeg/ffprobe (anim, vif), Playwright + Chromium/Chrome (anim; Playwright берётся из `competitors/.venv`),
Higgsfield CLI (платные пути), `uv` + faster-whisper (ASR видео). Модули импортируют друг друга
как top-level (`from concepts import …`), поэтому запуск — из папки `factory/` или `python factory/factory.py` из корня.

| Слой | Модули | Что делают |
|---|---|---|
| CLI | `factory.py`, `vif.py`, `docs_ref.py` | точки входа; `docs_ref.py` генерирует [reference/cli.md](reference/cli.md) |
| Общее | `core.py` | пути, JSON, реестр, блокировка состояния, коды выхода |
| Планирование статики | `prompt_builder.py`, `concepts.py`, `pack.py`, `lint.py`, `dossier_import.py` | детерминированные промпты, концепты и однофакторные вариации, пачки для чата, линтер досье, импорт досье |
| Исполнение статики | `jobs.py`, `static_exec.py`, `hf_cli.py`, `executors/higgsfield_api.py` (заглушка) | журнал заданий, исполнитель через Higgsfield CLI, мост CLI |
| Финальная граница генераторов | `provider_request.py`, `copy_bank.py` | фактический argv/payload, схема, речь, review произвольных инструкций, медиа по SHA, привязка к плану; общий реестр разрешённых фрагментов |
| Выход статики | `outputs.py`, `textcheck.py` (+ `ocr_windows.ps1`), `imagecheck.py`, `credits.py`, `export.py` | ingest → реестр/галерея/csv, OCR текста, проверка PNG, сверка кредитов, пакет для CP |
| Анимация | `anim.py`, `anim_compile.py`, `anim_layout.py`, `anim_render.py`, `anim_qa.py`, `anim_still.py`, `anim_art.py`, `anim_art_review.py`, `anim_music.py` | контракт и компилятор, политики раскладки, рендер Chromium+ffmpeg, QA, PNG-статика финального кадра (`anim still`, вердикт/экспорт), реестры фонов и музыки |
| Видео | `vif_plan.py`, `vif_recipes.py`, `vif_concepts.py`, `vif_script.py`, `vif_brand.py`, `vif_copycheck.py`, `vif_ledger.py`, `vif_exec.py`, `vif_assets.py`, `vif_edit.py`, `vif_assemble.py`, `vif_qa.py`, `vif_asr.py`, `vif_audit.py` | заказ → план → леджер трат → исполнение → монтаж → QA |
| Ролик-пояснение | `explainer.py`, `explainer_render.py`, `explainer_tts.py` | партия, голос (edge-tts через `uv`), раскладка, кадры Chromium (браузер `anim_render.ChromiumStates`) → ffmpeg, QA, вердикт, выдача — [explainer.md](explainer.md) |
| Референсы | `reference.py`, `reference_card.py`, `reference_prompt.py`, `reference_vision.py`, `reference_measure.py`, `reference_video.py`, `reference_video_prompt.py`, `reference_find.py`, `reference_make.py`, `reference_compare.py`, `reference_library.py`, `reference_adapt.py` | поиск референсов, разбор картинки и ролика в карту, перевод идеи на наш продукт, компилятор промпта, план и ревью партии, сверка, проверка на одинаковость, библиотека видов — [reference.md](reference.md) |

Подробности по каждой подсистеме — в её разделе: [statics.md](statics.md), [concepts-packs.md](concepts-packs.md), [anim.md](anim.md), [video.md](video.md).

## Тесты

В изолированной копии волны 51: `python -B -X utf8 factory/tests/run51_l8a.py l8a-final` из корня staging запускает затронутые
регрессии урока 8A, L6, Kling, voice-video, provider_request и реестра через неизменённые стражи `run38.py`.
Исторический снимок досье в этой копии отсутствует: раннер использует `MiniDossier` и явно синтетические недостающие секции
только для подготовки входов тестов компилятора/транспорта; производственный snapshot не заменяется. Тесты реального досье этим
раннером не запускаются. Логи/JSON результата — `factory/test38-<label>.*`, временные файлы — `.test38/` и `.test51/`.
Настоящая MP4-интеграция нового маршрута имеет явный skip до доступности ffmpeg/ffprobe и `FACTORY_TEST_FFMPEG=1`; локальные проверки
порядка, длительности, аудио и отказов работают с fake-probe. Полный продакшен-контент и качество генератора это не подтверждает.
Для части B тот же runner расширен: `python -B -X utf8 factory/tests/run51_l8a.py l8b-green` включает UGC-B, страж всей волны 51,
исполнитель ChatGPT, copy/lint, PNG/OCR, гипотезы и landscape-регрессии. PNG/WAV-фикстуры создаются stdlib внутри `.test51`.
Seed: `python -B -X utf8 factory/tests/seed_lessons51_l8b.py`; он проверяет evidence всех L8, L9 не изменяет.

Fix2 включает edit, export/outputs, verdict_tx (test_brief38/test_fix38/test_fix38_r2), vif_edit и отдельные
`test_brief51_fix2`, `test_brief51_edit_live` в разрешённый список run51_l8a. Живые проверки запускаются
Claude отдельно от офлайн-раннера, из корня копии с `PYTHONPATH=factory`:

```powershell
$env:FACTORY_TEST_LIVE='1'
python -B -m unittest factory.tests.test_brief51_edit_live -v
$env:FACTORY_TEST_FFMPEG='1'
python -B -m unittest factory.tests.test_brief51_fix2.AudioFix2.test_real_decoded_aac_silence_renders_without_nan factory.tests.test_brief51_ugc_b.Brief51UGCB.test_real_mp4_subtitles_are_read_from_rendered_pixels -v
```

Первый набор использует существующий ChromiumStates, настоящий Windows OCR и локальные тестовые
одобрения в временной папке. Генераторов и сети нет; без FACTORY_TEST_LIVE=1 — явные skip. Нужны
установленные зависимости ChromiumStates и Windows OCR. Для второго нужны ffmpeg/ffprobe на PATH.
Статусы L9.10/L9.11 повышены по брифу, при провале живой приёмки их нужно вернуть в partial; L9.12 остаётся partial.

Изолированный прогон BRIEF-38: `python -B -X utf8 factory/tests/run38.py full-fix1` из корня staging.
Все записи ограничены factory; сеть и реальные генераторы запрещены. Непомеченный внешний вызов — ошибка, не SkipTest.
Белый список: текущий Python с известным локальным CLI либо точными байтами зарегистрированного fake-скрипта и допустимыми аргументами;
точная команда Node для fake DOM; PowerShell только с локальным read-only ocr_windows.ps1 и PNG внутри factory.
Произвольные -Command, Python -S/-I/-E и незарегистрированный -c запрещены. Guard принудительно наследуется Python-child даже при env={},
ошибка sitecustomize завершает child. Отказы всех PID собираются в JSON; ожидаемые отрицательные тесты отмечены отдельно,
любой неожиданный отказ делает runner неуспешным. ffmpeg-интеграции пропускаются только по явной разметке тестов с причиной.

```sh
# из корня проекта (C:\Users\Max\ai-stack\nexpanse)
python -m unittest discover -s factory/tests -t .
# только документация и инструкция Hermes
python -m unittest factory.tests.test_docs factory.tests.test_hermes_manual
# только анимация
python -B -m unittest discover -s factory/tests -t . -p "test_anim_*.py"
```

- Тесты не ходят в сеть и не тратят кредиты (Higgsfield подменяется `tests/fake_higgsfield.py`).
- Анимационным и видеотестам нужен **ffmpeg/ffprobe** на PATH. В обычном PATH его нет; рабочая сборка лежит у Hermes:
  bash — `export PATH="/c/Users/Max/AppData/Local/hermes/tools/ffmpeg-9.0.1-win32-x64/bin:$PATH"`;
  PowerShell — `$env:PATH = "$env:LOCALAPPDATA\hermes\tools\ffmpeg-9.0.1-win32-x64\bin;$env:PATH"`.
  Сам `anim` при запуске ищет эту сборку автоматически (`anim.py:ensure_ffmpeg`), тесты — нет.
- Фикстуры — `tests/fixtures/` (замороженные реестры anim, фикстуры раунда 18 и т.д.); unit-тесты anim не зависят от живого реестра,
  живой реестр проверяет отдельный `tests/anim_live_integrity27.py`.
- Файлы `tests/anim_*.py` без префикса `test_` — смоук-скрипты и вспомогательные модули прошлых раундов, discover их не запускает.
- `tests/test_brief30.py` (статика `anim still`): гейты проверяются на поддельных PNG/OCR без Chromium/ffmpeg/OCR; класс
  `LiveStillTests` — живой Chromium + Windows OCR (≈4 с), пропускается не на Windows, без Playwright или с `FACTORY_SKIP_LIVE=1`.

## Стражи, которые держат согласованность

| Тест | Что падает и когда |
|---|---|
| `tests/test_docs.py` | `docs/reference/cli.md` отстал от кода; у команды нет примера `factory.py <команда>` / `vif.py <команда>` в доках; не описана ось планирования (`concepts-packs.md`), ось или шаблон anim (`anim.md`), файл в `presets/` (`presets.md`); битая относительная ссылка; документ не связан с оглавлением |
| `tests/test_hermes_manual.py` | верхняя команда `factory.py` или ось планирования не упомянута в [HERMES.md](../HERMES.md) (только упоминание, не процедура); `capabilities --json` неполон |
| `tests/test_concept_audit.py`, `concepts audit` | семантический конфликт в отрендеренных промптах концептов |
| `tests/test_lint.py`, `tests/test_dossier_rules.py` | правило досье нарушено в копии |

Стражи проверяют **наличие** упоминаний (команда с примером, ось, шаблон, файл пресета, ссылка), а не смысл: пустой `help=` у флага, неверная
процедура или устаревшая цифра их не роняют. Смысловую полноту проверяет Codex-критик экзаменом по докам (`_staging29docs/REVIEW-docs-1.md`:
20 реальных просьб, ответ только по докам, затем сверка с кодом) — повторять после крупных изменений.

## Переменные окружения

| Переменная | Для кого | Что делает |
|---|---|---|
| `PYTHONIOENCODING=utf-8` | все | кириллица в выводе на Windows |
| `FACTORY_UNATTENDED=1` | автономные прогоны | только хуки банка; ad-hoc `--hook` → код 3 (`core.py:unattended`: всё, кроме пустого и `0`) |
| `VIF_HF_CLI` | платные пути | argv Higgsfield CLI (JSON-список или путь к exe; npm-обёртка `.cmd`/`.bat` заменяется на `node …/higgsfield.js` или отклоняется — cmd.exe режет многострочный промпт); `__disabled__` запрещает любые вызовы — так запускать всё офлайновое и тесты |
| `FACTORY_NOW` | **только тесты** | фиксирует «сейчас» (дата батча, id, сезон хуков); в рабочей сессии не ставить |
| `VIF_TEST_CRASH_AFTER_RAW` | **только тесты** | аварийно завершает процесс после записи сырого ответа (проверка восстановления); в рабочей сессии — никогда |
| `TEMP`/`TMP` | anim | временные файлы браузера; preflight использует системный temp и удаляет scratch |
| `FACTORY_SCRATCH` | anim preflight | существующий доступный каталог для `preflight27-*`; по умолчанию системный temp. Для `--dry` выбирайте вне `factory/` |
| `HF_API_KEY`/`HF_API_SECRET` | — | `executors/higgsfield_api.py` — заглушка, ключи путь не включают; не выводить и не копировать |

## Как внести изменение (чек-лист)

1. **Новая команда или флаг** — в `build_parser()` (`factory.py`, `anim.py:register`, `vif.py:build_parser` или `register` в `vif_exec/vif_edit/vif_assemble`).
   Дай аргументу `help=` — он попадёт в справочник. Затем: пример вызова и смысл — в нужный раздел `docs/`; строка в [HERMES.md](../HERMES.md),
   если команда для чата; `python docs_ref.py`; тесты.
2. **Новая ось планирования статики** — это не одна строка: `concepts.py` — `AXES`/`PLANNING_AXES`, умолчание в `axis_defaults`, валидация значений
   (`_valid`/`_new_valid`), кандидаты (`_candidates`, `explicit_candidates`), снимок (`resolve_snapshot`), какие секции промпта ось вправе менять
   (`SECTION_AXES`), атрибуция (`attribution_flags`), правила аудита; `prompt_builder.py:build_concept_prompt`; `pack.py` — меню, порядок mix,
   русские подписи `LABELS`; парсер (`choices` у `--vary`/`--axis`). Тесты: однофакторная вариация меняет только свои секции, отказы
   несовместимых значений, `concepts audit` — 0 конфликтов. Описание — в [concepts-packs.md](concepts-packs.md) и HERMES.md.
   Ось статики **не становится** осью видео или анимации: у `vif_plan.py`/`vif_concepts.py` и `anim_compile.py:AXES` свои списки.
3. **Новый шаблон anim** — `anim_compile.py:TEMPLATES`, `presets/anim/templates/`, политики в `anim_layout.py`; описание в [anim.md](anim.md).
4. **Новый хук / концепт / формат / персона** — правка `presets/*.json` по [presets.md](presets.md), затем `python factory.py concepts check`,
   `python factory.py concepts audit`, тесты. Правка пресетов меняет их отпечаток (`presets_hash` в `capabilities`).
5. **Изменение денежного пути** (журнал, леджер, капы, подтверждение) — только с тестом на двойную трату/потерю результата и разбором критика.
6. Прогнать весь набор тестов (с ffmpeg). Обновить [decisions.md](decisions.md), если изменение — решение Max.

## Цикл «Claude + Codex» (как строился завод)

1. Claude пишет ТЗ `BRIEF-N.md`: scope-lock (какие файлы можно трогать), контракты, обязательные тесты, запреты (сеть, деньги, git).
2. Codex исполняет в **изолированной копии** (staging-папка вне `factory/`, например `_stagingNN/` в корне проекта), пишет `REPORT-N.md`.
   Лаунчер — `.cmd` с полным путём к `codex.exe` (`%LOCALAPPDATA%\OpenAI\Codex\bin\<hash>\codex.exe`), stdin из `NUL`, промпт ASCII со ссылкой на ТЗ.
3. Claude перепроверяет сам: тесты (включая ffmpeg-тесты, которые Codex в песочнице запустить не может), diff против ТЗ, живые промпты/картинки.
4. Codex-критик (`REVIEW-BRIEF-N.md` → `REVIEW-N.md`) ищет, что сломано или нечестно; находки проверяются Claude, затем исправления.
5. Установка в `factory/` — Claude, с бэкапом (`state/backup-*`, `_backup-*` в корне проекта). Старые BRIEF/REPORT/REVIEW — история: [history.md](history.md).

Подробный плейбук делегирования — `C:\Users\Max\Memory\Context\playbooks\codex-delegation.md`.
