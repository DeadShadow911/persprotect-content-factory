# HERMES.md — как чат-агент работает с заводом PersProtect

## Карточка смысла перед любой генерацией (Max 06.11.2026)

Новая партия, картинки или видео, уходит в `gen`, `vif.py submit` или `cp produce` только с карточкой смысла со ссылками на досье:
`python -B -X utf8 factory/factory.py gen --batch <dir> --confirm-images 4 --meaning ca_friend` (ca_friend — пример id карточки). Карточку проверяет
`factory.py meaning check <карточка>`, id для ссылок — `factory.py dossier refs`. Нет карточки — спроси Max; `--no-meaning "причина"`
только со словами Max в причине.

## Статика: боль × разные форматы
`matrix` — метод Max 03.11.2026, процедура [docs/statics.md](docs/statics.md). `factory.py matrix list` — боли и рецепты; `factory.py matrix refs --direction leaks` — живые статики конкурентов;
`factory.py matrix plan --direction leaks --n 8` — просмотр и проверки. Партию (`--batch-id … --reviewer max --evidence "слова Max" --meaning <карточка>`) бот пишет только после фактических слов Max и одобренного разбора смысла.
`factory.py matrix formats [--static]` — форматы Runneth из банка `presets/runneth_formats.json`: среда, воронка, число статичных примеров.
`factory.py matrix format --slug statistic` — один формат: определение, когда брать, воронка, свежесть и статичные примеры с хуками.
`factory.py matrix adheart-top --dir DIR` — лучшие живые картинки из сохранённых поисков AdHeart; бесплатно
`factory.py matrix adheart-search DOMAIN --niche N --out DIR --confirm-searches 1` — новый поиск AdHeart по сайту рекламодателя; каждый поиск только по слову Max
`factory.py matrix adapt AD_ID --dir DIR --direction SP --out OUT [--base PATH]` — такая же картинка с нашими словами: разметка образца, текст из банка выражений, сборка; около цента
`factory.py matrix adapt-set AD_ID --dir DIR --out OUT` — один образец в шести направлениях
`factory.py matrix adapt-page --out OUT` — страница сверки: образец и наши версии
`factory.py matrix adapt-bases --out OUT --batch-id ID --gen-root DIR --reviewer max --evidence "слова Max"` — заказ фото-основ к образцам: пишет партию, сам не рисует
`factory.py matrix chain-check FILE` — связка смысла креатива: форма, без денег
`factory.py matrix critic-blind FILE --out OUT` — критик только по картинке, без знания оценок; для проверки самого критика
`factory.py matrix critic FILE --out OUT` — критик пытается сломать связку картинка, текст, следующий шаг; итог считает код
`factory.py matrix card-new ID --ref-image PATH --ref-note "чем цепляет"` — карточка копии образца: этапы образец, идея, основа, сборка, критик, одобрено, размножение
`factory.py matrix card-set ID --stage idea --file idea.json --by claude` — заполнить этап
`factory.py matrix card-advance ID --by max --evidence "слова Max"` — следующий этап; с идеи, критика и одобрения только со словом Max
`factory.py matrix card-back ID --stage idea --by max --note "почему"` — вернуть назад; позже собранное устаревает
`factory.py matrix card-show ID`, `factory.py matrix card-board` — карточка и доска этапов
`factory.py matrix concepts [--json]` — концепты формата из `presets/format_concepts.json`: id, формат Runneth, бренд образца, число вариантов.
`factory.py matrix coverage [--concept FC02] [--json]` — концепт × направление: сколько вариантов в каждом из 7 направлений и чего не хватает.
`factory.py matrix samples`, `factory.py matrix draw --sample cat --meaning <карточка>` — 6 направлений образца без кредитов, после одобренного разбора смысла. `factory.py matrix meaning`, `factory.py matrix trends` — смысл и тренды.
`factory.py matrix multiply --concept FC01` — один формат × разные углы: просмотр и проверки; партию бот пишет только после слов Max (`--batch-id … --reviewer max --evidence "слова Max"`).
`--directions SP,LK` и `--not-drawn` сужают набор вариантов (уже нарисованное пропускается), `--batch-id auto` берёт ближайший свободный `MX-<дата>-NN`.

## Урок 17: longread

`longread` — пост с длинным текстом от первого лица, процедура [docs/statics.md](docs/statics.md). `factory.py longread rules`,
`factory.py longread posts` — только чтение (посты с проверками). **Пост одобряет только Max**: `factory.py longread approve --id A --reviewer Max
--evidence "слова Max"` — только после его слов. `factory.py longread preview --id A --dest DIR` — превью в ленте, 0 кредитов. Пост идёт от
страницы PersProtect, не от «обычного пользователя».

## Урок 16: mascot-story

`vif.py mascot-story` — анимационная история с маскотом, процедура [docs/video.md](docs/video.md). `vif.py mascot-story dna`, `vif.py mascot-story scripts`
— только чтение (сценарии с проверками). **Сценарий одобряет только Max**: `vif.py mascot-story approve --id A --reviewer Max --evidence "слова Max"` —
только после его слов. `vif.py mascot-story storyboard --id A` — сцены, клипы, промпты и оценка кредитов, ничего не отправляет;
`vif.py mascot-story animatic --id A --dest DIR` — бесплатный черновик с голосом Microsoft. Клипы — только по «go» Max на сумму.

## Урок 15: callout

`callout` — обращение к сегменту прямо на картинке, процедура [docs/statics.md](docs/statics.md). Рисует браузер на одобренных фото, 0 кредитов.
`factory.py callout structures`, `factory.py callout candidates`, `factory.py callout variants --n 4`, `factory.py callout show --id CO3` — только
чтение. `factory.py callout drafts` печатает черновики обращений A/D: **в банк их пишет только `hooks draft`, одобряет только Max** (`hooks approve`).
Для **callout plan/render/album бот спрашивает разрешения**: `factory.py callout plan`, `factory.py callout render --batch DIR`,
`factory.py callout album --batch DIR`. `factory.py callout verdict --batch DIR --id ID --value approve --reviewer Max --reason "слова Max"` —
только после слов Max. Обращение по возрасту и «CALLING ALL» запрещены линтером.

## Урок 14: rescue

`vif.py rescue` — спасение почти готового ролика, процедура [docs/video.md](docs/video.md). Диагноз и локальная починка бесплатны.
`vif.py rescue tools --problem lipsync` — таблица инструментов урока; `vif.py rescue diagnose --video FILE --script script.txt` — склейки,
звук, речь, шум; губы оценивает человек (`--lips bad`, `--occluded yes`). `vif.py rescue plan --problem lipsync --video FILE --audio voice.wav`
собирает шаги; **платные шаги бот не отправляет**: запрос — только после утверждения озвучки и «go» Max на сумму.
`vif.py rescue extract`, `vif.py rescue clean`, `vif.py rescue mux` и `vif.py rescue check` — локальная починка и проверка; в готовый ролик
идёт только музыка со статусом approved.

## Урок 13: infographic

`infographic` — инфографика, график, диаграмма по референсу, процедура [docs/statics.md](docs/statics.md). Рисует браузер, 0 кредитов.
`factory.py infographic refs` — скелеты, образцы урока, палитры; `factory.py infographic ideas` — пять разных идей с промптами;
`factory.py infographic show --idea IG03 --refine less,figures` — одна идея, её строки с происхождением, ворота и промпт.
`factory.py infographic brief --funnel spam-b` печатает запрос урока для ChatGPT; `factory.py infographic import --file answer.json`
проверяет ответ модели теми же воротами. Для **infographic plan/render/album бот спрашивает разрешения** по действующей политике Hermes:
`factory.py infographic plan --idea IG03`, `factory.py infographic render --batch DIR`, `factory.py infographic album --batch DIR`.
`factory.py infographic verdict --batch DIR --id ID --value approve --reviewer Max --reason "слова Max"` — только после слов Max.
Свой текст не сочинять: строки — только квиз, банк хуков, словарь продукта, банк цифр с источником.

## Урок 11: comparison

`comparison` — отдельный маршрут до интеграции со Studio, процедура [docs/statics.md](docs/statics.md).
`factory.py comparison list` показывает пары; `factory.py comparison freeze --check` проверяет хеши.
`factory.py comparison interview --file answers.json --save interview.json` задаёт один вопрос;
`factory.py comparison interview --file next.json --resume interview.json --prompts-only` выводит только готовые промпты.
`factory.py comparison plan --pair diy_kitchen_table --angle data_brokers --labels none --headline H013`
готовит образец. Для **comparison plan/review/render/qa/album/critic бот спрашивает разрешения** по действующей политике Hermes.
`factory.py comparison review --batch DIR --reviewer Max --evidence "слова Max"` — только после фактических слов Max о точных промптах.
Обычный gen с --confirm-images N только после согласия на этот образец; затем ingest.
`factory.py comparison render --batch DIR`, `factory.py comparison qa --batch DIR`,
`factory.py comparison album --batch DIR` готовят локальную картинку, проверки и просмотр.
`factory.py comparison critic --batch DIR --id ID` — необязательный совет по версии без текста, не approve.
`factory.py comparison blind --batch DIR --id ID --reviewer Max --seen "увиденное до брифа" --understood yes`
— **только после слов Max**, после показа версии без текста на секунду. Не сообщать ожидаемый смысл перед просмотром.
Без актуального yes обычные verdict/export не пройдут; FAIL/UNVERIFIED не обходить. После yes нужен отдельный verdict Max.
Своя сцена: `factory.py comparison draft --file pair.json`, затем
`factory.py comparison approve --id custom_hands --reviewer Max --evidence "слова Max"` — только реальное одобрение.
Повтор подложки: `comparison plan --plate ID --ratios 9:16 --theme dark` ставит одобренную 4:5 по центру
1080×1920 без обрезки/генерации; новые review/QA/blind/verdict обязательны. Без --plate каждый размер получает своё фото.
`--theme dark|light` входит в SHA. Наложение Geist: полоса заголовка, пилюли подписей/CTA, белый разделитель;
не поместился заголовок — отказ и короткие варианты банка. H013 предварительно помещается; H163/H164 — отказ по 11 словам.
Интервью сохраняет явные и производные ответы отдельно; смена пары обновляет сцены, смена направления сохраняет продукт/аудиторию.
Для concepts=2/3 завод запрашивает недостающие разные пары. Нет сцен у направления — draft/approve либо другое направление, skip не зацикливается.
Размещение только as_scene, свет только совместимый с парой. Строгий фотографический шаблон; illustration в fix1 недоступна.
OCR согласуется по независимым семьям; единичный шум не бракует точные чтения, повторяемое лишнее слово — FAIL,
нет OCR или подставной движок — UNVERIFIED. Живые фотографические тесты запускает Claude, не генератор.
Подписи закрыты до датированного решения; предлагать --labels none, не дописывать разрешение самому.
Иллюстрация — только явно --visual illustration, с записанным отклонением от урока.

Волна 51, урок 9: `factory.py edit plan --from ID --file edit.json` → `edit run` → `edit qa` →
`edit verdict` → `edit export`. Подробные спецификации всех операций: [docs/statics.md](docs/statics.md#правка-готовой-статики-урок-9).
Fix5: ChatGPT и типизированная HF-материализация вклеивают только адаптивную маску внутри delta;
снаружи и в именованных protected остаётся A. Единственный B — `img/<id>.png`, `.raw.png`
хранит исходную генерацию и не выдаётся. Для старого B без вердикта: `factory.py edit composite --batch out/AIF-BATCH --out out --state state`
(для HF — реестр B, обычно state-vif), затем qa. Команда локальна, доступна в рамках задачи
без нового разрешения; повтор идемпотентен и восстанавливает прерванную перепривязку.
Смещение/перерисовка, изменённый SHA или вердикт — отказ. Шов FAIL сохраняет B для диагностики,
но блокирует QA/approve/export: покажи окна и suggested_delta, подготовь новый план с более
широкой оболочкой плеч/силуэта и защитами; не расширяй маску сам. Нет актуального
edit-composite.json — «вклейка не выполнена». visual одежды/героя по-прежнему решает человек.
Fix6: свидетельство сверяется с пересчётом из A/raw и точными байтами B; JSON не заменяет QA.
Перед выдачей проверяются journal/results/registry, SHA и спорные/заблокированные jobs.
Если повтор composite обнаружил повреждённые входы транзакции, эта пачка остаётся blocked
с причиной, а общий state освобождается для других пачек. Не выдавай такой B.
Если после commit не обновились галерея/CSV/списки, следующий composite повторит ingest
по отдельному edit-composite-refresh.json до успеха; не удаляй маркер вручную.
Fix8: восстанавливай через `edit composite` и при общем незавершённом указателе.
Если указатель чужой, команда ничего не меняет: сначала доведи указанную пачку, затем текущую.
При повреждённых входах блокируются только своя пачка и её подтверждённая запись реестра.
Галерея скрывает картинку при конфликте контракта и других отказах gate; B с чистой
технической проверкой, ожидающий первого решения человека, остаётся видимым.
Без дополнительного вопроса в рамках поставленной задачи: plan, copy-draft, qa, локальный run (ui/product/resize/upscale).
`copy-approve`, `asset-review`, `verdict` — только после фактических слов Max, без выдуманного evidence.
ChatGPT run требует согласованное число `--confirm-images N`; для HF — request-preview → review Max →
котировка → отдельное go на сумму → штатный `vif.py submit --confirm-credits N` → wait/fetch. Не повторять unknown.
Экспорт — после одобрения B и согласия Max на выдачу, как остальные экспортные команды Hermes.
Нельзя брать чужой баннер как A, считать старый approve разрешением нового текста/перевода, добавлять приписки,
выдавать увеличение пикселей за восстановление деталей. Новая копия проходит банк/досье; PASS не равен approve.
Fix1: общий verdict/import/export тоже требуют человеческое решение с SHA B и спецификации; agent или
пустое evidence не принимаются. Линтер проверяет баннер и UI вместе, включая утверждённую копию.
Для одежды/личности visual UNVERIFIED закрывается только просмотром и собственным verdict B при PASS
остальных проверок. Любой другой UNVERIFIED, остатки разметки, B=A или повреждение protected блокируют выпуск.
Конфликт screen/protected требует явного occlusions. PNG с tRNS нужно заранее конвертировать в RGBA;
лимит входа 100 MiB/20 млн пикселей. JSON спецификации/перевода/request-review допускает UTF-8 BOM.
Fix2: HF `edit plan --state state` берёт A; `vif.py fetch --state state-vif` сохраняет B.
Для materialized B всегда передавай `--state state-vif` в edit qa/verdict/export; точный путь реестра и
пачки возвращён в static-sources.json. Отзыв A блокирует B и при разных реестрах.
Нетекстовые upscale/wardrobe/person/ui/product допускают copy/boxes пустыми, но QA должен подтвердить
OCR-пустоту A; в B допустим только согласованный UI внутри экрана. Отсутствующий OCR не даёт PASS.
Обычный UGC verdict/import и даже export --all-verified требуют действующий человеческий approve по SHA
и непустое evidence; доска 3:2 экспортируется в просмотренных пикселях. Обычные CP-причины могут быть пустыми.
В монтаже почти тишина (пик микса ≤ −70 dBFS) проходит без loudnorm; обычный звук нормализуется как раньше.

Волна 51, урок 8A: `vif.py ugc-story interview --file …` задаёт один вопрос и сохраняет ответы наперёд; полный бриф —
`ugc-story plan --brief …`. `ugc-story package --file <story-card.json> --manifest <refs.json>` доступен после реальных изображений,
содержательной QA и человеческих решений по SHA. Герой — синтетический демонстратор, продукт — UI; обещание связано с первым экраном
квиза, речь из банка/разрешённой копии, без выдуманных отзывов и видимых приписок. Покажи Max `request-preview.json`, после его слов повтори
`package --reviews <reviews.json>`, затем обычные `cost` и `submit --confirm-credits N` по отдельному согласию на сумму.
Входы только изображения; `voice-video` не заменяет урок 8. `ugc-story video-qa` проверяет файлы и SHA-QA;
`ugc-story assemble --model … [--render]` собирает одну ветку с нативным звуком. Неизвестная поверхность/Custom — preview-only.
Часть B: `ugc-story reference-plan` → `reference-status` (полный image prompt pack) → `reference-batch` → штатный
`factory.py gen --confirm-images N` только по согласию Max. Доски ChatGPT — 3:2, 16:9 через него запрещён. Затем
`reference-qa` (реальный PNG, OCR, enum-факты) → `reference-approve` только по словам человека → `reference-derive`
(точные кропы одобренной доски) → собственные QA/approve → `reference-export`. UI импортируется точно, одежда — отдельные looks.
Технический PASS не ставит verdict; изменение SHA отзывает зависимости. Без файлов — awaiting_references, без финальных видеопромптов.
Повторный package сохраняет batch/journal; при unknown новая ревизия запрещена. Весь сценарий проходит линтер, включая сочетание body/CTA.
После assemble: `ugc-story post-start`, `post-stems`, `post-voice`, `post-translate-export`, `post-translate-import`, `post-music`,
`post-subtitles`. ElevenLabs speech-to-speech, Demucs и HeyGen выполняются вне завода. Импорт проверяет SHA, ASR, длительность,
окна речи, сумму stems; переводятся только ON CAMERA, затем пересборка и музыка. Субтитры — финальная ASR, точная копия и OCR MP4.
Человек утверждает голос/права/перевод/изображения; агент не создаёт эти решения. `ugc-story examples` честно показывает непросмотренные
24 медиа; `lesson-hypothesis plan|report --lesson L8` регистрирует сравнение, отсутствующие метрики not_measured. Форматы и команды —
[docs/video.md](docs/video.md).

Волна 47: `lesson-hypothesis plan|report --lesson L6|L7` — только чтение и план эксперимента (запуск и решение — Max); `diagnostic export` и `emotion-hook export` регистрируют файлы для отчёта.

Волна 50 (видео с утверждённым голосом, уроки 2, 4, 6): `vif.py voice-video recipes` → `voice-video voice add --file … --name … --transcript … --reviewer max --evidence "<слова Max>"` (только после того, как Max прослушал и утвердил дубль; сам голос не выбирай) → `voice-video voice list` → `voice-video plan --recipe presenter|emotion --image <кадр> --voice "<имя>"` или `--recipe asmr --image <кадр> --hook "<хук банка на предмете>"` → покажи Max `request-preview.json`, после его слов — тот же `plan … --request-review <файл>` → `vif.py cost` → `submit --confirm-credits N` **только по кнопке Max на эту сумму** → `wait` → `fetch` → `voice-video sheet --video …` и ролик Max целиком со звуком.

Волна 47 (урок 6, эмоциональный хук): `vif.py emotion-hook start --angle …` → `lock` (карточка) → `keyframe` (кадр по подписке) →
`qc` → `video` (запрос с котировкой; **review Max и согласие суммы обязательны**) → `video-qc` → `caption` (только после PASS) → `verdict` (только по
словам человека). Сам ничего платного не отправляй; реплики и подписи не сочиняй — только ID банка из `start`. Волна 49: тот же маршрут на Kling 3.0 — `lock --model kling3_0` (одна сцена или `--shots auto`) или `--model kling_o3_image_reference` (одна сцена, `video --elements a.png,b.png` — фото героя); `--shots custom` только предпросмотр; длительность — из числа слов реплик (`lock` подскажет); видео-референс Kling не принимает.

Волна 47 (урок 7, превью диагностики): `diagnostic interview --file answers.json --save spec.json` ведёт девять вопросов урока по одному;
показывай Max `question_ru`, `ack` и пять `options`; «покажи другие» — запиши `"more"` в ответ шага и передай `_offered` из прошлого ответа;
допущения из `assumptions` перескажи Max; при `clarify` — ровно эти варианты и `reason`. `diagnostic plan --file spec.json` → `diagnostic render
--batch DIR` (локально, 0 кр.) → `album`-показ PNG → `diagnostic verdict` (только по словам человека; `--confirm-text`, если текст UNVERIFIED и
человек прочитал все строки) → `diagnostic export`. Генеративный вариант — `--route generated`, перед `gen` обязателен `diagnostic review` по словам
Max. `diagnostic list`, `diagnostic quiz` — чтение; `diagnostic quiz-import` — только по просьбе Max (пресет не меняет).

BRIEF-45 (урок 5, текст на поверхности): `surface interview --file answers.json --save spec.json` ведёт восемь вопросов урока по одному;
показывай Max `question_ru` и `examples` (3–6 вариантов; если `shortage=true` — вариантов меньше, причина в `rule`, покажи её), записывай его ответы в
answers.json и вызывай снова — ответы наперёд не переспрашиваются,
а при `clarify` предложи ровно эти варианты как есть (у варианта материала бывает поле `surfaces` — применяй его вместе с `value`), не переписывай
текст сам; `--prompts-only` печатает финал как три абзаца. `surface plan --file spec.json` (или `--hook H001 --surfaces a,b,c`) делает один образец
или ровно три креатива на трёх разных поверхностях (совпадение категории или тира — заметка в `surface_plan.notes`, передай её Max). **Любой
surface-батч generated-маршрута перед `gen` требует `surface review --batch DIR --reviewer Max --evidence "слова Max"`** — Max читает точные
промпты; без записи review `gen` откажет; вызывай review только сразу после слов Max и с его словами в evidence. Дальше обычные `gen --confirm-images N`, `textcheck`,
`album`, `verdict`, `export`. `surface list`, `surface hooks --angle spam_calls`, `surface next` — чтение; `surface draft`/`surface approve` — только
по словам Max (approve — человек). Системное окно, push, чек, спина/живот/ноги, лицо открыты решением Max 19.10.2026 — планируются как остальные
(review Max перед `gen` обязателен); 2:3 — ChatGPT, 16:9 — только `--model nano_banana_2` (кредиты, по кнопке Max; интервью само ставит эту модель
и пишет `model_note`), 21:9 и прочее — отказ, передай причину Max. `--route overlay` сохраняет батч `static_formats` волны 41 (плита без текста + локальный текст; дальше `formats plates`/`formats render`
и согласования волны 41, не `surface review`); видимая копия оверлея — только хук, `--copy concept` добавляет строки концепта лишь по явной просьбе Max,
`--model nano_banana_2|nano_banana_pro|gpt_image_2` — кредиты, только по кнопке Max. `style-preset submit --plan DIR --confirm-credits N --evidence "слова Max"` регистрирует попытку и печатает запрос
MCP (отправляет Claude), `style-preset merge/fetch/review/status` — журнал, результат, человеческий вердикт; сумму и вердикт не подставляй.

BRIEF-44: `cadence status` — чтение ритма CP «тестовый пак: вторник и пятница».
Это же расписание возвращает `learn next` в поле cadence и в текстовом выводе.
Покажи окна «сделано/открыто/пропущено» и строку `reminder`, если есть пропуск. Никаких отправок,
штрафов и платежей; статус не разрешает запуск генерации. `--since` позволяет прочитать прошлые недели.
`hero-stage --batch BATCH --setting podcast|stage|interview|workspace` планирует декорацию героя;
тот же `--setting` у `vif.py avatar draft`. Профессии, квалификации, регалии, СМИ и отзывы в речи/тексте запрещены.
`prompt export --batch BATCH --target midjourney --save prompt.json` выдаёт JSON и TXT из плана/концепта.
Человек сам генерирует картинку; `import-external --file image.png --generator midjourney --prompt-file prompt.json`
проверяет PNG/OCR/банк и создаёт галерею. `krea`, `reve` и другие генераторы используют тот же маршрут.
Не считай технический PASS человеческим approve; затем обычные `verdict` и `export`.
Identity внешней картинки требует отдельного own + human; происхождение external само разрешения не даёт.
`fal models`, `fal plan --file request.json`, `cfg sweep --file request.json`, `fal status --batch BATCH`
работают офлайн; `fal submit --batch BATCH --confirm-usd N --evidence "слова Max"` требует точной суммы,
но сейчас живой транспорт не установлен. Null-прайс — quote_required, адаптер partial/provider_key_required.
Не подставляй сумму/ключ, не заполняй request_reviews за человека и не повторяй unknown.
Подробности и ограничения: [статика](docs/statics.md), [видео](docs/video.md), [ритм](docs/learn.md).

Волна 41: новый `studio new --media static|animated` по умолчанию предлагает показ, формат с русским превью,
раскладку `text_layout`, стиль `render_style`, шрифт `typography`. Конкретный формат переключает рекомендацию на тест одной оси.
`pack --mode showcase` сохраняет текст и направление, меняет минимум три оси между каждой парой и включает новый формат.
`pack --mode test` — прежний A/B; `studio new --mode test` сохраняет прежний сценарий заказа. Старые заказы не мигрируют автоматически.
Команда `formats`: `list`, `tried`, `untried`, `next --n 10`, `inspire --ad ID`, `draft --from-ad ID`,
`approve ID --reviewer Max --reason "слова человека"`, `plates --batch PATH`, `render --batch PATH`.
Ни исследование, ни draft не разрешают запуск. Черновик требует человека; needs_max_decision запрещён.
Показ карточки → согласие → образец → оценка → согласие на пак сохраняются. Сцены модели без текста,
текст локально через `anim still`; полностью локальные форматы — без модели, 0 кр. Генерация сцены только по кнопке Max.
`brand=on` не меняет выбранный шрифт. `needs_font` честно сообщает fallback и недостающую OFL-гарнитуру.
При `missing_slots` выбирай совместимый формат: квиз/чек-лист/сравнение/шаги/чат/SMS/scan требуют минимум две строки body из банка,
не дописывай их. Для C23–C27 без body доступны, например, F14/F15/F27/F34. Локальным карточкам — только исполнимые CSS-стили;
фотографический стиль требует плату. Перед новым планом студия обновляет эксперименты, сохранённые планы отмечает `planned` для новизны,
готовые с актуальным QA — `qa_pass`. Состав согласованного пака не меняется; FD-копия опробованного формата не считается новой.
`lessons coverage --variety` показывает разнообразие отдельно от прежнего балла. Подробности: [статика](docs/statics.md).

Локальный пульт Max — `console`: `python -B -X utf8 factory/factory.py console --port 8765 --no-browser` — [docs/console.md](docs/console.md); занятый порт автоматически заменяется свободным, фактическая ссылка печатается в терминале; деньги и квота только по кнопке Max.

Привязка согласий к просмотру (Fix-1): получи `studio card --order <id> --telegram --json` и покажи Max поле `text`.
Сохрани `version` и `card_sha256` этого ответа; после слов Max передай их в `studio approve --card` **и**
`studio approve --pack` как `--expect-version <version> --expect-card-sha256 <card_sha256>` (с прежними evidence/credits/images).
Перед показом образца вызови `studio preview --order <id> --json` (для картинки перед зумом — `--stage image`),
покажи именно `files` и сохрани `version/sha256`. В `studio review` передай `--expect-version`, `--expect-sha`
и `--expect-file <file>` из показанного снимка; для explore повтори `--expect-file` для всех четырёх PNG в порядке списка,
а SHA возьми верхний, совокупный. Этап review должен совпадать с preview. Студия сверяет ожидания и пишет согласие под одной
блокировкой; при «образец изменился, обновите» покажи новый снимок и дождись новых слов Max. Не подставляй свежий SHA
к старому ответу. CLI без новых флагов совместим с прежними вызовами. Контракт JSON — [docs/studio.md](docs/studio.md).
Fix-2: хеш карточки пака включает файл и SHA одобренного образца, для explore — всех четырёх PNG.
После замены и повторной оценки образца покажи новую карточку пака; прежний ответ Max к ней не переносится.
В staging 40b Fix-3 фактический запрос проверяет общий финальный шлюз. При отказе `request_review`
покажи точный план и полный состав текста для человеческого согласования по [контракту](docs/lessons.md).
Не создавай review сам и не вызывай генератор напрямую. Согласование инструкций не заменяет кнопку
на сумму/квоту; неподтверждённый media id требует fetch и проверки происхождения.

Старые completed PNG без `artifact_binding` можно оценивать обычным одиночным/групповым verdict:
в его транзакции после проверки своего job/id/пути/PNG записывается SHA с `origin: legacy_at_verdict`.
Для массового перехода без одобрений служит `bind-legacy`: из корня проекта команда `python -B -X utf8 factory/factory.py bind-legacy --batch factory/out/<batch> --dry`,
затем `python -B -X utf8 factory/factory.py bind-legacy --batch factory/out/<batch>`. JSON-отчёт: bound, already_bound, refused и каждый id/SHA/причина;
dry не меняет registry, реальный запуск атомарно сохраняет пригодные привязки (`legacy_bind`), отказанные не меняет,
при отказах код 4. Это служебный переход, не слова Max об одобрении. Failed job со своим PNG допускает reject/rework
с SHA, approve запрещён. Подробнее — [QA](docs/qa.md).
При pending WAL `bind-legacy --dry` отказывает без recovery и без изменения данных.

Во время отправки студийной картинки команда изменения заказа ждёт на общем lock с сообщением
«идёт генерация картинки N, согласие изменится после неё»; таймаут 10 с означает отказ без изменения согласия.
Ожидающая команда имеет приоритет перед следующей картинкой; gen затем повторно проверяет согласие.

## «Сделай 40 разных статик» — разведка через студию

**Правило общения с Max (08.10.2026):** всё, что уходит Max в Telegram, — по-русски и человеческими словами: что делаем и зачем, что получится, сколько стоит и сколько ждать, что ответить. Никаких внутренних кодов (id профилей, персон, сцен, стилей, `brand=off`, «неактивные оси», отпечатки) в сообщениях Max.

Из корня проекта. `<id>` — заказ, `<sample-dir>`/`<pack-dir>` — созданные батчи.
`<M>` = card.pack.images после исключений, `<R>` = оставшееся число из status (при первом gen R=M).

1. `python -B -X utf8 factory/factory.py studio new --media static --mode explore --set n=40 --json` →
   `python -B -X utf8 factory/factory.py studio card --order <id> --json` (для себя) и
   **`python -B -X utf8 factory/factory.py studio card --order <id> --telegram` — Max получает ЭТОТ текст дословно** (решение Max 08.10:
   служебные коды `object_phone · S30 · dark_dramatic` ему непонятны). Не пересказывай карточку своими словами и кодами; если нужно
   добавить что-то — одной строкой ниже, по-русски, без идентификаторов.
2. После «утверждаю» Max: `python -B -X utf8 factory/factory.py studio approve --order <id> --card --evidence "<слова Max>"` →
   `python -B -X utf8 factory/factory.py studio go --order <id> --sample --json`.
   Кнопка на 4 PNG → `python -B -X utf8 factory/factory.py gen --batch <sample-dir> --confirm-images 4` →
   `python -B -X utf8 factory/factory.py results --batch <sample-dir>` →
   `python -B -X utf8 factory/factory.py ingest --batch <sample-dir>` →
   `python -B -X utf8 factory/factory.py album --batch <sample-dir> --json` → показать четыре образца Max.
3. `python -B -X utf8 factory/factory.py studio review --order <id> --v approve --evidence "<слова Max>"` фиксирует SHA четырёх PNG.
   Только после завершения образцов и до запуска пака:
   `python -B -X utf8 factory/factory.py studio set --order <id> --set drop_profiles=night_flash,home_ugc`.
   Исключение затрагивает лишь остаток; первые четыре разных профиля полного плана остаются образцами и видны в карточке.
   Снова показать карточку, утвердить и оценить те же четыре файла для новой версии. Повторно их не генерить.
   При M=0 заказ закрыт после оценки, пак не создаётся.
4. Отдельное согласие Max: `python -B -X utf8 factory/factory.py studio approve --order <id> --pack --credits 0 --images <M> --evidence "<слова Max>"` →
   `python -B -X utf8 factory/factory.py studio go --order <id> --pack --json` → кнопка →
   `python -B -X utf8 factory/factory.py gen --batch <pack-dir> --confirm-images <R>`.
   При частичной генерации `python -B -X utf8 factory/factory.py status --batch <pack-dir>` и кнопка на оставшееся число.
   Unknown не пересылать. Отозванные/устаревшие карточка, оценка или согласие блокируют кнопку и gen.
5. После завершения results/ingest: `python -B -X utf8 factory/factory.py album --batch <pack-dir> --page 1 --per-page 10 --json`.
   Затем остальные страницы, стабильный порядок ID. CLI Telegram не отправляет; Hermes выдаёт MEDIA и подписи.
   `python -B -X utf8 factory/factory.py dupes --batch <pack-dir> --against-registry 200 --json` — диагностика похожести.
6. По словам Max: `python -B -X utf8 factory/factory.py verdict --batch <pack-dir> --ids AIF_001_v1_1x1,AIF_002_v1_4x5 --v approve --reviewer max --reason "<слова Max>"`.
   reject/rework — по соответствующему решению. Групповой вердикт атомарный, фиксирует SHA артефакта job. Одиночный --id прежний.

Прямой `python -B -X utf8 factory/factory.py plan --explore --n 24 --seed 123 --no-refs` — локальная разведка; чат остаётся в студии.
Нужные policy команды перечислены в REPORT-38.md. Сам smart_policy здесь не меняется; все approve/review/gen только после слов/кнопки Max.
`dupes` — только диагностика похожести; визуальные предупреждения не блокируют альбом.

## Агент CP (решение Max 06.10.2026)

Полный маршрут — [docs/cp.md](docs/cp.md). `cp library import-competitors`, `cp library sync-own`,
`cp library sync-competitors`, `cp library list`, `cp context`: собрать источники и цифры.
`python factory.py cp week --n 5` → показать Max русский brief.md и статусы ставок.
`python factory.py cp produce --week 2026-W41 --all` → только готовая статика по недельной
квоте 300 картинок, без кнопки на пачку. `--bet ID --limit 1` — проба одной картинки.
`cp critic --batch <dir>` → проверка, `cp gallery --week 2026-W41` → показать локальную галерею
Max/CP; внешняя отправка требует отдельной задачи. Recommended не ставит verdict.
После ручного экспорта/запуска и learn sync — `cp close --week 2026-W41`.
Видео/video_edit — только план, деньги по go Max. 1909/sandbox_locked не повторять: 10+ минут.
`cp context` показывает carriers с базами и допустимыми ID; указанный concept не заменяется другим.
Квота общая для всех --state, неделя по реальным часам; FACTORY_NOW не сбрасывает её.
Обычный gen и студия также ждут общую блокировку Codex. После старта процесса unknown не возвращает квоту.
`cp close` считает файлы ставки с даты экспорта; переиспользованная база исключена, stale не даёт win/kill.

`personas add --id <id> --label "<RU>" --look "<EN adult>" [--from-ref R012] [--dossier P1]`
добавляет героя; refs set-roles с identity — только по решению человека.
`hooks draft --text "<EN>" --angle spam_calls --source <bet>` — draft/use=false.
**`hooks approve H173 --by max` — только сразу после явных слов Max**, никогда самостоятельно.
Обычные gen/студийные согласия остаются прежними; исключение по квоте только cp produce.

> Короткая процедура для чата. Полная документация завода — [AGENTS.md](AGENTS.md) → [docs/README.md](docs/README.md); точные флаги —
> [docs/reference/cli.md](docs/reference/cli.md). Студия — [docs/studio.md](docs/studio.md), что работает — [docs/learn.md](docs/learn.md),
> досье — [docs/dossier.md](docs/dossier.md); статика [docs/statics.md](docs/statics.md), пачки [docs/concepts-packs.md](docs/concepts-packs.md),
> анимация [docs/anim.md](docs/anim.md), деньги [docs/money-and-safety.md](docs/money-and-safety.md), поломки [docs/troubleshooting.md](docs/troubleshooting.md).

**Единственный источник правды для Hermes (и любого чат-агента).** В начале каждого разговора про креативы: `python -B -X utf8 factory/factory.py
capabilities --json` и этот файл. Новая команда/ось завода появляется здесь в том же изменении (`tests/test_hermes_manual.py` иначе падает).
Если `capabilities` даёт `manual_complete: false` — скажи Max «инструкция завода отстаёт от кода: <manual_gaps>» и используй только описанное здесь.

Все команды: workdir `C:/Users/Max/ai-stack/nexpanse`, префикс `python -B -X utf8 factory/factory.py`. Отвечай Max по-русски, коротко.
Higgsfield CLI для `gen` — в PATH Hermes (`%LOCALAPPDATA%/hermes/tools/node-26.7.0-win32-x64`).
Без вопроса (Max, 03.10.2026, `smart_policy`): `pack`, `pack options`, `show`, `gen` (только сразу после кнопки), `album`, `verdict`, `redo`,
`status`, `textcheck`, `results`, `ingest`, `concepts list`, `capabilities`; `anim pack/render/qa/album/verdict/capabilities`,
`anim art list/inspect/verify`, `anim music list/inspect`. Остальное — с вопросом к Max. `studio …`, `learn …`, `dossier …` пока **не** в этом
списке: если `smart_policy` спросит подтверждение — это ожидаемо, пока Max не решит расширить список.

## Заказ по формату своими словами (с 02.11.2026)

Если Max называет формат из уроков, сначала: `python factory.py catalog route "<его слова>"`. Ответ содержит формат, точные команды, деньги и что нужно от него. Покажи это коротко и выполни первую команду маршрута. Если каталог просит уточнить — покажи варианты, не выбирай сам. `catalog list` — всё, что завод умеет; `catalog show <id>` — один формат. Эти команды только читают.

## 1. Любой заказ креатива — один маршрут: СТУДИЯ (с 05.10.2026)

Max пишет «хочу статику / анимированную статику (с музыкой или без) / видео / пак креативов» — **всегда через `studio`**. Не придумывай
вопросы, варианты, сцены, тексты и цены сам: их считает завод (данные рекламы `learn`, досье, банк хуков, только исполнимые значения).
Всегда передавай `--json` и строй сообщения из ответа. Заказ, начатый до студии (`outputs/creative-order-2026-10-05-191104`), доводи по его
собственному журналу; новые — только через студию.

1. **Что умеем / что работает** (если Max не сказал, чего хочет): `studio menu` → коротко пересказать.
2. **Новый заказ:** `studio new --media static|animated|video --json`. Что Max **уже явно сказал** — сразу передай, даже до основы:
   `--basis own:PP_036` / `--set ratio=1:1` / `--set brand=off` / `--set music=none` / `--set image_source=higgsfield` (завод применит, когда
   сможет проверить, или скажет, почему нельзя — и не подменит рекомендацией). «Сделай сам / как считаешь» — `--quick`: это **предложение**,
   карточка пометит «не подтверждено Max».
3. **Раунд вопросов:** ответ `next` → `group` и `questions` (≤ 5). Один раунд = **один `clarify`**: каждый вопрос — его `question`, варианты —
   ровно `options` (первый — ⭐ рекомендация; в подписи — `label` и короткое `why` с цифрой и датой из ответа). «Ещё N» — `studio options
   --order <id> --key <k> --json`. Своё от Max — найди подходящее значение в `options`; если ничего не подходит — скажи, что исполнитель так
   не умеет, и предложи ближайшие варианты. Своего рекламного текста нет: только хуки из вариантов. `notes` раунда (сезон Medicare, механики
   конкурентов «нужен новый концепт», «данных рекламы нет») — перескажи одной строкой.
4. **Ответ Max:** `studio set --order <id> --set k=v [--set k2=v2] --json` → следующий раунд (`--set k=` — снять пункт или просьбу). Сменил ранний пункт — завод сбросит зависимые
   (скажи, что сброшено); вернул прежнее — вернёт и их.
5. **Карточка:** когда `done: true` — `studio card --order <id>` (текст) → отправь Max **как есть** (все параметры, весь текст на креативе,
   сценарий видео, цена, проверка, ⚠ ворота). `✗` — карточку утвердить нельзя: поправьте пункты. Приписка из шаблона («Illustrative example»,
   «Dramatization», «Actor portrayal») — по поправке Max 05.10 маршрут держим: другой хук/формат, либо **сам Max** решает, что формату она нужна
   (`studio set --set disclosure=allow` — только его словами).
6. **Утверждение** — только словами Max («утверждаю», «да, карточка ок»): `studio approve --order <id> --card --evidence "<его слова>"`.
   Сам не утверждай, рекомендации — не согласие.
7. **Образец:** `studio go --order <id> --sample --json` (один раз на заказ; повтор ничего не планирует). В `next` — кнопка:
   по подписке «Сгенерить (1 картинка по подписке · 0 кр.)» → `gen --batch … --confirm-images 1`; Higgsfield — «Сгенерить (N кр.)» →
   `gen --batch … --confirm-credits N`. Затем `album --batch … --json` (MEDIA:).
   - анимация: после генерации `studio attach --order <id>` (возьмёт картинку образца; проверит пропорции, OCR всего текста и что текст не уедет
     при зуме) → покажи Max → `studio review --order <id> --stage image --v approve|rework|reject --evidence "<слова>"` → `studio go --order <id>
     --render` (локально, 0 кр.) → отправь MP4 (MEDIA:). Если `next` после `attach` говорит «картинка не годится» — не показывай её как
     готовую: перескажи причину (каких слов нет, что лишнее, что уедет при зуме) и предложи новую генерацию или другую картинку; одобрить
     такую картинку завод не даст. Запасной путь, если исполнитель по подписке недоступен: тот же промпт из `studio card
     --json` (`sample.prompt`) в приложении ChatGPT → `studio attach --order <id> --file <оригинал png>`;
   - видео: `go --sample` пишет план vif → дальше строго по [docs/video.md](docs/video.md) (бюджет леджера, «go» Max на сумму, `submit` по фазам,
     сборка, `vif.py qa --render <папка>` с PASS) → `studio attach --order <id> --file <итоговый mp4 этого запроса>` (без QA сборки — отказ).
8. **Оценка образца** — слова Max: `studio review --order <id> --v approve|rework|reject --evidence "<слова>"` (привязывается к SHA-256 файла;
   файл перечитывается при каждом следующем шаге). «Переделать» — `rework` и новый заказ `studio new --like <id>` с изменённым пунктом.
9. **Пак (статика и анимация):** `studio card --order <id>` (вариации и цена пака) → Max согласует → `studio approve --order <id> --pack
   --credits N --evidence "<слова>"` (по подписке N = 0) → `studio go --order <id> --pack --json` → кнопка из `next` → `gen` → `album` → `verdict`.
   Генерация прошла частично — `status --batch …` и кнопка на оставшиеся (N = сколько осталось), не прежнее число. У инфографики (C17–C22) пака
   нет — только образец; другой формат или модель — новым заказом.
   Для анимации — по каждой вариации `attach --variant <item>`, затем `go --render`. **Пак видео студия не планирует:** после одобренного
   образца — `studio new --like <id>` с одной изменённой осью.
10. **Продолжить:** `studio list` (дата, основа, этап) → `studio card --order <id>`: блок «Ход заказа» — что сделано, перепроверено с диска
    (оценка к изменённому файлу помечена «не действует»), в `next` — что делать на этом этапе, включая сохранённую кнопку генерации.
    `studio new` отказал — заказ всё равно сохранён (id в тексте отказа): `studio next --order <id>`. «Ещё такой же» — `studio new --like <id>`
    (медиа то же; разрешение на приписку не наследуется — его снова даёт Max).

**Что работает / что генерить дальше / план для CP:** `learn next` (70 % — вариации своих концептов с оценкой CP 4 → 3 → 2, 30 % — механики
виннеров конкурентов; решение Max 05.10) и `learn report` (концепты, лучшая версия файла, срезы с метками «повторяется на N концептах /
держится на … / мало независимых данных»). Пересказывай цифры с датой снимка и меткой; срез — наблюдение, не причина; оценка CP «2» бывает
одной покупкой — не называй это виннером. Снимок старше 3 дней → предложи `learn sync` (читает PostHog и админку, ≈2 мин).
Досье: `dossier angle A3`, `dossier personas`.

## Max's rules (03.10.2026)
- A concept is produced as a **pack of 4** (3–4): image 1 = base, 2–4 = variations; Max chooses what changes.
- Money: **only after Max pressed «Сгенерить (N кр.)» for that exact pack**. One button = one pack. Never pass `--allow-risky`, `--include-losers`,
  `--max-credits`; never raise caps; never edit presets, code, registry or batch files by hand.
- Copy comes from the hook bank and the factory's gates (lint, guardrails, «free» only in the CTA, OCR text check); never write your own ad text.
- Uploads to Drive/Meta and video are not part of chat packs unless Max asks separately.

## Управляемый заказ из чата (решение Max 05.10.2026)

Правила Max 05.10 (все существенные параметры до генерации; управление в чате; один образец → оценка → отдельное согласие на пак; деньги
отдельно от творческого согласия; без непрошенных приписок) в чате исполняет **студия** (раздел 1). [Creative Control](docs/creative-control.md)
— офлайн-форма `creative_control/wizard.html` и проверка брифа `python creative_control/module.py catalog|init|questions|validate|plan` (только
если Max сам заполнил форму); исполнитель зума Tixu `creative_control/tixu_zoom.py inspect|render|status` вызывает студия (`studio go --render`),
руками — только по [README](creative_control/README.md). Формат Tixu: готовая статика → плавный зум (breathe/push) → выбранный трек **или без
музыки** (`music.mode = none`). Ниже — справочник исполнителей, которые студия вызывает; для заказов из чата пользуйся разделом 1.

## Справочник: статика пачками напрямую (`pack`; студия делает это за тебя)
1. `concepts list` — concepts C01…C15 (C01/C02 approved, the rest draft — say so; C13–C15 are review drafts for the A15/A04 message/A16 statics).
2. «что можно менять у C01» → `pack options C01 --json`: per axis the base value, `top` alternatives (≤ 5, for buttons), `more_count`
   (`pack options C01 --axis <axis> --all` for the full list), companion changes («эксперт — вместе с эмоцией: решительная») and reasons when unavailable.
3. Plan (free): `pack --concept C01 [--size 4] [--vary <axis> | --mix a,b,c] [--change axis=value …] --change brand=on`.
   `--vary` = all variations change one element; `--mix` = each variation changes a different element vs the base; neither = default mix (say which).
   Without `--model`, all new statics use `static_default: chatgpt` (subscription). Use an explicit Higgsfield profile only when Max requests it: default=Nano Banana Pro, alt=GPT Image 2.5, grid=GPT Image 2.
   If a base already exists for the same concept/controls it is reused («база (уже есть)», 3 new images). Reuse means the base was **planned**
   before, not that its PNG exists: read `pack.base_ready`/`pack.base_status` and `pack.base_batch`/`pack.base_ref` from the new batch.json.
   `base_ready` requires a completed registry record bound to the source batch without base defects; it is not export approval.
   Base not ready → relay the warning and run `status --batch factory/out/<base_batch>` (its own batch needs its own button, or `--rebase`
   adds a new paid base). `--rebase` also re-rolls a defective base. `show` names the base slot in its header; `album` says «база (не готова)».
4. Show the plan: `show --batch <dir>` → short lines, price and risk flags. Subscription summary: «N картинок по подписке · 0 кр.», button «Сгенерить (N картинок по подписке · 0 кр.)» / «Изменить» / «Отмена». Higgsfield: «Сгенерить (N кр.)».
5. After the subscription button: `gen --batch <dir> --confirm-images N`; N is the number of new images, from pack.summary/generate_command. After a Higgsfield button: `gen --batch <dir> --confirm-credits <N rounded up>`. Unknown outcome → status/jobs, never resend. `--timeout`/`--interval` tune waiting.
6. `album --batch <dir> --json` → one `MEDIA:<absolute png>` line per passed image (Telegram album) + captions; blocked ones are listed with the reason.
   Only `text_fail` and `image_error` can be redone: offer `redo --batch <dir> [--ids …]` (subscription by default; explicit --model alt only for a requested Higgsfield reroll) (a new mini-pack, same button flow).
   `copy_policy` = the printed copy breaks today's dossier rules (old images): never offer it, not even with approval — offer a new `pack`.
   A download error — run `ingest --batch <dir>` again first (free). `failed` (e.g. nsfw), missing file or a lone ratio mismatch cannot be redone —
   offer a new `pack` instead.
7. Verdicts: `verdict --batch <dir> --id <item> --v approve|reject|rework [--reason "…"] [--reviewer max]` — record only what Max said.
   «Ещё таких, но спокойнее» is **not** a verdict: plan `pack like <item> --batch <dir> --change emotion=calm`.
   It preserves the item's creative controls and ratio, uses static_default for the new batch, adds compatible companions (e.g. `scene=S02` for C01) and prints them.
   No verdict is written; an explicit `--model default|alt|grid` selects Higgsfield. Only when Max himself said «переделать» use
   `--v rework --more "emotion=calm"` — it records rework and prints the equivalent `pack like` command. Planning is free; generation needs a new button.
8. Close: approved ids, folder `factory/out/<batch>/img/`, credits spent.

## Axes (what can change)
`hook` хук · `emotion` эмоция · `scene` сцена · `persona` персонаж · `archetype` тип героя (peer, aspirational, expert, striking, stylized, object) ·
`formula` формула (PAS / BAB / FAB / HSO / contrast) · `style` стиль · `text_density` объём текста (hook, hook_sub, hook_sub_cta, explainer, story) ·
`text_side` где текст (left/right/top/bottom) · `framing` кадр (headshot/half_body/full_body) · `vibe` типаж · `brand` фирменный стиль (on/off) ·
`format` формат · `ratio` пропорции (1:1 / 4:5 / 9:16).

## Other commands (when Max asks for more than a pack)
- `plan` — advanced planning (`--concept`/`--concepts`/`--from-file` with label/base one-factor designs, `--spread` legacy matrix); prefer `pack` in chat.
- `iterate --from <item> --change axis=value [--vary <axis> --n N]` — «то же, но …» from one specific image.
- `capabilities [--json]` — this self-description; run it first in every conversation.
- `status --batch <dir>` — what is sent / waiting / done; always before resuming.
- `textcheck --batch <dir> [--force]` — OCR text check of finished images (runs automatically inside `ingest`).
- `results`, `ingest` — journal → results.json → registry + gallery (run by `gen`; manual use only when Max asks to rebuild).
- `gallery`, `csv` — rebuild the HTML gallery / CP csv of a batch.
- `verdicts --batch <dir> --file <json>` — bulk verdicts exported from the HTML gallery.
- `export --batch <dir> [--zip]` — approved files of this batch plus its approved reused base, checked and copied from its source batch.
  Other source-batch items are excluded; manifests record `source_batch`. `--all-verified` is NOT approval; ask Max before exporting.
- `credits --batch <dir> --transactions <file>` — presumptive credit reconciliation.
- `jobs` — low-level journal for the MCP executor (Claude); Hermes uses `gen`, not `jobs`.
- `show`, `lint --batch <dir>`, `hooks rank [--angle …]`, `presets` — read-only views.

## Animated statics (`anim …`, local, 0 credits, no Generate button)
Full reference: [docs/anim.md](docs/anim.md). Chromium rasterises template layers, ffmpeg moves the background and mixes music; nothing is sent anywhere.
1. `anim capabilities` — axes, templates, layouts, profiles, art requirements.
2. Plan: `anim pack --concept C02 --template A04 --ratio 4:5 --vary art --size 4` (add `--dry --seed 0` to check without writing).
   - `--mode test` (default): base + variants, each changes **exactly one** axis; several axes in `--vary` → refusal `test_one_axis`.
     «варьируй арт, движение и музыку» = three separate test packs, or one `--mode showcase` pack.
   - `--mode showcase --size 4`: «показ 4 форматов» (A05 numbered stack, A10 two_plus_one, A14 paper editorial, A04 poster); template/layout/art change
     together (`interaction=true`) — a comparison, not proof of cause; 1:1 is refused (capacity).
   - Anim axes: `music`, `motion`, `font_profile`, `color_profile`, `template`, `hook`, `art`, `layout_variant`, `style_profile`, `timing_profile`, `duration_s`.
   - Templates: A01 hero + cards (`hero_fullbleed`, `hero_split`) · A02 big notification (`photo_scenario`: big question over a darkened photo, no phone UI) ·
     A03 numbered list · A04 physical carrier (poster, phone, notebook, sticky, letter, laptop, clipboard; `message`, 9:16 only: phone photo crop on top with the
     sender and one bubble on the screen, hook and scope below, needs `sender`/`message` roles — C14) · A05 process map · A06 booklet (9:16, and 4:5/1:1 in hands / on a table) · A10 service grid ·
     A13 two approaches · A14 editorial card · A15 dossier card (Contact record, Name/Phone/Address as masking bars, text printed on the carrier; `flat`, `flat_record_first`,
     `paper` 9:16 notebook page, `laptop` 4:5 screen — C13) · A16 checklist note (three authored items, neutral bullets; `flat`, `dark`,
     `notebook` 9:16; `paper` is only a style alias of `flat` — not a composition test — C15) · A17 task board (`board`, C16 draft/H082,
     two areas: Blocking and Removal requests, cumulative cards, separate email CTA; 20 s reveals 1.5/4.5/7.5/10.5/13.5, 15 s scaled proportionally;
     A15 non-overview highlights Name → Phone → Address, masks stay visible) · L0 approved flat static (`--source <id>`,
     text not editable, prototype only). A15/A16/A17 are 9:16 and 4:5 only (per layout: see `anim capabilities` → `layout_ratios`) and never
     enter `auto` or `--vary template`.
   - Honest refusals, never a smaller font or a substitute: `capacity`/`overflow` (text does not fit), `missing_surface` (no carrier art),
     `hero_geometry` (the face would be covered — currently A14 `hero_top_band`/`hero_editorial_overlay` for C02 in every ratio). Relay the reason and
     suggest another template, carrier, ratio or hook. Text comes only from the concept snapshot (no own copy; numbers only from proof points,
     so C01 H004 is refused; C02 H020 does not fit).
   - Draft concepts (C03…) also build — say they are draft copy.
3. `anim render --batch <dir> [--jobs 4]` (cache and resume), then `anim qa --batch <dir>`: technical / audio / layout / copy / text / rights.
   Exit 0 all PASS · 5 some UNVERIFIED · 4 some FAIL. While music is prototype (all 4 Mixkit tracks), `rights` = FAIL → exit 4 always;
   report per check: «техника/звук/вёрстка/копия PASS, текст …, права — прототипная музыка, в рекламу нельзя».
4. `anim album --batch <dir>` → captions + `MEDIA:` lines for the first 4 videos + `sheet.jpg`.
5. `anim verdict --batch <dir> --id <id> --v approve|reject|rework --reviewer max --reason "…"` — only Max's words; bound to the current MP4 hash.
6. Export: `anim export --batch <dir>` needs approved music, all six QA PASS and Max's approve — impossible today. `anim export --batch <dir> --prototype`
   only on Max's explicit request (PROTOTYPE_ names). Ask Max before either.
7. Exact-text statics (BRIEF-30, local, **0 credits, no music needed**): the settled final frame of any pack as a PNG — the text is the factory's
   gated copy typeset in Geist, the image model never redraws it.
   - `anim still --batch <dir> [--only <id> …]` → `stills/<id>.png` + QA technical / layout / copy / text (no rights/audio). Exit 0 all PASS ·
     5 some UNVERIFIED (an OCR conflict is never PASS) · 4 some FAIL. Not yet in the no-ask list — ask Max before the first run in a chat.
   - `anim album --batch <dir>` lists the stills: a caption with the still QA + `MEDIA:<abs>/stills/<id>.png` (no `sheet.jpg` needed when there is no video).
   - `anim verdict --batch <dir> --id <id> --v approve|reject|rework --reviewer max --reason "…" --still` — Max's/CP's words only; bound to the PNG hash
     (a re-run that changes the PNG voids the old approve).
   - `anim export --batch <dir> --stills` → `export-stills/` + manifest: only human-approved stills with all four checks PASS; the others are skipped.
     External step — ask Max before running it.
   - Example: «досье-карточка без кредитов» → `anim pack --concept C13 --template A15 --layout-variant laptop --ratio 4:5 --size 3`, then `anim still`,
     `anim album`; say that C13 is draft copy.
8. Art (read-only): `anim art list`, `anim art inspect --art <id>`, `anim art verify [--art <id>]`; `anim art add` is done by Claude, not in chat.
   Music: `anim music list [--approved --platform meta]`, `anim music inspect --track <id>` (read-only); `anim music import`, `anim music approve`,
   `anim music block`, `anim music audit` — only on Max's explicit decision (approve = Max's licence decision, never an agent).

## Explainer videos for landing pages (`explainer …`, local, 0 credits)
Full reference: [docs/explainer.md](docs/explainer.md). Scenes drawn in code + a free Microsoft voice (only the spoken text goes to that
service) + Chromium frames + ffmpeg. Made for landings, not Meta ads: the only template `spam_calls` draws «499 sites covered» and
«Removed», which the dossier forbids in ads.
1. `explainer capabilities` — templates, formats (`wide` 16:9, `square` 1:1), voice, checks.
2. `explainer new --template spam_calls` → prints the batch folder. Own text only from a file with Max's words:
   `--script <file> --evidence "<his words>"` (same scenes in order); never write the lines yourself.
3. `explainer make --batch <dir>` (~2.5 min) → voice, timeline, both formats, QA. Exit 0 all PASS · 4 some FAIL: name the failed checks.
4. `explainer preview --batch <dir> --at 2 20 50 [--format square]` → `MEDIA:` PNG lines to show frames in the chat.
5. `explainer status --batch <dir>` · `explainer qa --batch <dir>` (technical / sync / audio / captions / text / poster).
6. `explainer verdict --batch <dir> --v approve|reject|rework --reviewer max --evidence "…"` — only Max's words, right after he says them;
   bound to the current files (a re-render voids it).
7. `explainer export --batch <dir>` → `export/` with the landing file names; ask Max before running it.

## Defaults and facts
- `--model alt` (GPT Image 2.5): historical text check 0/11 defects vs Nano Banana Pro 2/11 (03.10). Without `--model`, plan/pack/iterate/redo use ChatGPT subscription for all statics, including info_grid. `--change brand=on`: PersProtect Geist/#0E93B8; also makes archetype/text_density/text_side/framing/vibe one-factor.
- Price ≈ 1.5 credits/image on GPT Image, 2 on Nano Banana Pro; a 4-pack ≈ 6, a pack on an existing base ≈ 4.5.
- Exit codes (statics): 0 ok · 2 copy gate (relay the rule) · 3 arguments/refusal (relay the reason and the suggested alternative) · 4 results/lock
  problems. `anim` adds 5 (UNVERIFIED / browser or OCR unavailable) and 6 (music rights).

## Инфографика и подписка ChatGPT (05.10.2026)

`gen --parallel N` (1–4, default 1): студия предлагает пак целиком, `--parallel` = число картинок пака, не больше 4; `--confirm-images` прежний, unknown/failed/ошибка песочницы останавливает новые запуски.
В одном explore-заказе картинки идут по одной при любом N. `jobs --release` ждёт подтверждённого выхода дочернего Codex (PID + время создания), даже после смерти владельца; таймаут с неудачным kill сохраняет unknown и маркер. Если данные ребёнка отсутствуют, release отказывает; выход ребёнка не разрешает автоматический повтор.
Отмена до вызова исполнителя не расходует попытку. При `persistence error` новые отправки остановлены: проверить перечисленные
индексы и ошибки сохранения; соседние результаты обрабатываются. `go --render` сначала использует выбранный готовый рендер заказа,
включая успешную повторную попытку; изменённый одобренный образец требует повторного согласования.

info_grid: C17/G01 и C18/G02 approved, C19–C22 draft (назвать статус). `pack --concept C17 --size 1` — default chatgpt, 0 кр. и квота; `--model grid` — 2k/high, 6,5 кр.; `--ratios 4:5` доступен. Оси ratio и model (grid/alt/default/chatgpt); другие оси фиксированы. Для этих концептов не добавлять автоматически --model alt или brand=on. `pack options C17` показывает доступность.

По решению Max подписка — default всех статик; summary «N картинок по подписке · 0 кр.», после его кнопки «Сгенерить (N картинок по подписке · 0 кр.)» — только `gen --confirm-images N` на этот батч. N — новые отправляемые items. Не передавать --confirm-credits; не запускать mixed-model и FACTORY_UNATTENDED=1 для подписки. Unattended planning без явного Higgsfield --model отказывает, автоматического fallback нет. 0 кредитов, расходуется квота подписки. Speed/native size см. docs/statics.md. После timeout — status, unknown никогда не пересылать. Остальная выдача через textcheck/album/verdict/export прежняя; low_res не заменяет review.

`model` — ось grid-концептов; `ratio` — формат кадра.

## BRIEF-36: дать референс в чате

`refs` — локальный реестр. Сначала `python factory.py refs add image.png --roles layout,style --source "Max"`,
потом `python factory.py pack --concept C01 --size 1 --ref R001:layout`.
`refs list --json`, `refs show R001`, `refs verify` проверяют выбор. До 3 изображений;
layout/style/identity используются только в разрешённых ролях. Identity выбирает человек
для картинки с человеком. `--grid-style-ref G01` явно добавляет PNG рецепта как style.
`pack like`, `iterate`, `redo` наследуют refs и prompt_rev; `--prompt-rev 2` — явный переход.
Новая статика по подписке: 0 кр., после решения Max `gen --confirm-images N`.
Приписки пусты; только явное `--disclosure allow` / `studio set --set disclosure=allow`
возвращает текст шаблона. `forbidden_text` и `text_unchecked` блокируют «готово»;
оператор сообщает причину и предлагает `textcheck --batch <dir>`.

Если `gen` отказал до отправки из-за `forbidden_text` в старом `pack like`/`redo`,
перепланировать с `--prompt-rev 2`. `--disclosure allow` — только по явному решению
Max. Отказ происходит до расхода квоты/кредитов. Ошибка после старта Codex —
`unknown`, повторно отправлять нельзя. `BEFORE`, `AFTER`, `Removal requested`
сохраняются как подписи формата при omit.


### C23: exact approved exposure casting pack

Use `studio set --set pack_values=exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50`; the first is the sample, not an automatic alternate cast. `studio options --key pack_values` shows only this explicit casting list. C23/H172/S19 (A17, P3) freezes every other field: modal headline, exact CTA, natural photo at home with smartphone, mild concern, beside-person text, brand on, subscription source, 9:16, whole-frame breathe 5%, 15s, 1080x1920. See [studio.md](docs/studio.md) for source_sha256 music binding and license blocker. Read all four `casting` prompts and `frozen` fields from the card; no PP036/C01 or C02/grid substitution. This is planning only: native Codex image_gen is handled separately; do not claim a factory native executor or use API/Higgsfield fallback. No image or render is produced by planning. Card approval, sample SHA review and separate full-pack approval remain distinct.

### Four static approved briefs: C23–C26

For static-only rehearsal use C23/H172; C24/H090 (same four exact single casts); C25/H121 (care_daughter_mother, care_daughter_father, care_son_mother, care_son_father); C26/editorial_contact_card (pack_values=H090,H150,H074,H092, no portrait). New concepts are draft unmeasured hypotheses with approved brief copy, not inherited performance or media approval. Use `studio new --media static --basis concept:<id>`, then `studio set --set concept=<id>` before exact fixed values and the sample-first pack_values. C26 JSON `editorial` and its text card show all semantic focuses/linked headlines. See [studio.md](docs/studio.md) for the complete fixed controls and exact lists. Static cards have no motion/music/duration; do not apply the historical animated C23 music/zoom contract to them. Paired casts are combination comparisons, not a one-causal-gender finding. Free CTA is known email breaches only, never a free phone/address/profile search; no unrequested visible disclaimer. Native size remains subject to QA without silent crop/stretch. Planning does not create media or a native Codex executor, approve cards or authorize samples/packs.



### C27 — first revised design, static and animated

Use `studio new --media static|animated --basis concept:C27`, select `concept=C27`, its fixed values and the exact
ordered `pack_values=exposure_woman_75,exposure_man_75,exposure_woman_40_50,exposure_man_40_50` list. See
[studio.md](docs/studio.md) §C27. C27/H172/S23 freezes the registered full-frame photographic serif profile:
large high-contrast serif headline lower-left in a readable reserved zone; separate bottom CTA strip, face/phone
uncovered. Brand palette stays on; Geist is replaced only for this registered profile. H172 and the exact PersProtect
CTA are the only visible text. Card/snapshot/audit bind this profile, not arbitrary prompt edits.

Static image planning and animated local zoom both use the existing Studio/static planner path. Animated C27 is
15s breathe +5% whole-frame / 30fps / 1080x1920, with matching top-level/frozen motion and exact9:16 source guard.
Audio always requires Max's explicit selection, not inherited Beautiful Dream or default silence. Selected registry music discloses loudnorm -18 LUFS / -1.5 dBTP and fade-out 1s in the card; card approval must cover this processing.
`music=none` is supported only as a selected choice; registry music keeps the common license gate. TEST none cards
are not production approval. No image generation, render, sample acceptance or full-pack authorization follows from
planning. Keep historical C23–C26 unchanged; defer the other three revised designs and never reuse rejected originals.
# Волна 39: уроки, статика и Higgsfield-видео

`lessons coverage/gaps/show` измеряет покрытие; `research context/objections/journey` читает существующее досье. По умолчанию новые explore-планы получают контекст, wardrobe, bank-only копию, 4C/So What warnings и рекомендацию модели в карточке; ChatGPT остаётся 0 кр. Сценарии и точные примеры — [docs/lessons.md](docs/lessons.md), [docs/statics.md](docs/statics.md), [docs/video.md](docs/video.md), [docs/anim.md](docs/anim.md).

«Дай примеры урока» → `refs import-lessons --dry`, затем импорт по задаче. Никогда identity; лимит половины пачки и отсутствие повторов встроены. «Другой герой» → `iterate --vary-person <approved id>`: тот же текст/раскладка, максимум две правки. «Сначала герой, потом текст» → `plan --explore --method compose` → обычные gen/approve → `compose --from <id> --hooks K` → `anim still` QA → отдельный still verdict/export. «Проверь картинки» → `critic --batch <dir>`; advisory, человек принимает решение.

«Новые инфографики» → `grids draft --angle spam_calls --n 6` → `grids check-set --file ...` → показать черновики → `grids approve <id> --evidence "слова Max"`. До слов Max use:false. `plan --explore --with-grids` ограничивает approved-гриды 20%.

«Физический хук» → `vif.py physical-hook start/lock/keyframe/qc/video/concat`; выбранная модель Seedance 2.0 по умолчанию, 6с, 9:16, без голоса и музыки. Красная геометрия блокирует видео. С 10.10.2026: из `start` предлагать системы с `mark: STRONG` (`soap_cut`, `sand_slice`, `clay_slice`), у RISKY/WEAK показывать `mark_reason`; длительность спрашивать и передавать `lock --duration N` (целое, ≥ 3; Seedance 2.0 — 4..15); Max показывать `report_ru` из QC, а из `video_handoff` — `header`, `watch_for`, `risks`; при `ready_to_send: false` (не Seedance 2.0) сказать, что схема модели не снята, и не отправлять; отказ `QC answer contradicts itself … repeat QC` — повторить `qc`, не править ответ; `OCR does not read the exact hook` — кадр перегенерировать, а не спорить с OCR; старая карточка («lock it again») — заново `lock`. После ролика — `vif.py physical-hook audit --file card.json --prompt-file <кадр>/prompt.txt --image frame.png --qc frame-qc.json --request <LESSON>/batch.json --video-qc video-qc.json --video hook.mp4` и назвать `score`, слои `structure/frame/clip` и невыполненные правила; 100 % бывает только с роликом и его QC. После QC PASS по конкретному кадру сразу показать один модельный план с ценой/quote_required. «Аватар» → `vif.py avatar draft/approve/stage/pip`; три спикера при not sure, сценарий утверждает Max; речь, ракурсы и липсинк через HF. Редактирование → `vif.py image-edit`; список моделей → `vif.py models`, точный промпт → `vif.py video-prompt`, план → `vif.py model-plan`.

«Оживи одобренное локально» → `zoom batch --ids ... --profile push|pull_out|pan|tour|punch_in`. Источник approved+SHA, MP4 получает новый ID и требует `zoom verdict`, затем `zoom export`. `zoom subtle` только планирует платное I2V на 3–5с. Если текст unchecked — просмотреть весь ролик, не выдавать автоматический PASS. Музыка none либо полный rights/export_gate.

Перед любой платной отправкой получить актуальный `vif.py cost`, показать точный набор и сумму. Только сразу после явного go Max: `vif.py submit --batch ... --confirm-credits N --note "слова Max"`. Кап не заменяет согласие, неизвестная цена не равна нулю, unknown никогда не повторяется. Эти команды — сценарии для оператора; `smart_policy` в этой волне не менялась. Предлагаемые правила для её отдельного обновления перечислены в REPORT-39.md.
# Fix-1 — маршруты уроков

`studio quiz --file out-studio/lesson-quiz.json` → восемь вопросов по одному → секционный промпт.
`studio quiz --file out-studio/lesson-quiz.json --set layout=no` — ответ на текущий вопрос.
`plan --explore --lighting "soft studio light" --camera film --n 24` — выбранные свет и камера.
Карточка explore N≤24 показывает critic=on: после `gen` критик запускается автоматически, предупреждения advisory.
`vif.py avatar quiz` / `avatar quiz --file answers.json` → девять вопросов; `avatar draft --angle spam_calls --brief answers.json` → структурированный черновик.
`vif.py prompt-test --file request.json` — дешёвый тест промпта Nano Banana 2 Lite, сначала quote, затем точный go.
`vif.py revision-set --file edits.json` — набор правок картинки/видео/голоса, все платные планы требуют котировки и go.
`vif.py physical-hook video-qc --file card.json --video finished.mp4` — критик кадров готового видео + revise.
`vif.py physical-hook concat --video part1.mp4 --video part2.mp4 --ending AIF_001_v1_9x16` — локальная склейка частей и approved концовки.
Preset-ID Higgsfield и create_voice не выдумывать: пока нет локально подтверждённого каталога/CLI-схемы, эти пункты partial.

Fix-2: `plan --explore --model-route auto --model-task illustration` показывает Recraft; доступны также text_heavy,
prompt_adherence, prompt_test, alternative_render, native, angles, edit. Это совет, не переключение исполнителя или согласие на трату.
Персона с from_ref прикладывает собственный разрешённый identity; lesson-файлы и их копии identity не получают.
После HF image-edit и fetch показать новый AIF-ID статического результата и запросить его оценку; лишь после approve
следующая правка использует новый ID. Максимум две правки. Не наследовать старое одобрение и OCR.
У physical-hook показать `hook_shortfall`, если банк не дал семь строк, и индивидуальные оценки/геометрию систем.
RED удерживает маршрут; revise сначала сообщает, что сохраняется, затем что исправляется.
# Дополнение 40b

`lesson-workflow short-bank` / `short-plan` — отбор существующих коротких hooks и реальный план.
`lesson-workflow experiment` / `advance` — hook → angle → format → offer, переход только по
сопоставимым результатам и явному решению Max. `lesson-workflow video-experiment` / `video-collect`
готовят три отдельных платных плана Seedance и общий QC; каждый submit требует обычного go/ledger.
`avatar select-speaker` вызывается после выбора одного из трёх профилей; до выбора сценария нет.
`research quality` — содержательная оценка creative и Meta primary text с основаниями, без approve.
`voice-design plan` использует готовый voice_id/element и instruction; enhance добавляет разметку подачи
через instruction Qwen, сохраняя слова сценария. Весь TTS prompt проверяется повторно перед отправкой.
Клон требует own identity-решения с SHA, lesson/competitor по хешу запрещены. `voice-design room --denoise`
локально обрабатывает WAV; шумоподавление отдельно от Enhance. `style-preset list` показывает реальные presets,
`style-preset plan` проверяет собственную схему Canvas: approved source_video из fetched job и config.
Другие presets требуют своего снимка. Цена quote_required; пока нет контрактов котировки/результата,
формат заблокировано, вручную не запускать. Для полного `video-prompt` preflight нужен `--media-file`.
Explore info_grid автоматически получает критерии урока 3; критик остаётся advisory.
`image-edit --target-ratio` переносит формат через fetch и требует нового verdict результата.
`physical-hook reveal` анимирует text/logo области утверждённого ending; нужен отдельный verdict видео.
Точные входы и примеры: [docs/lessons.md](docs/lessons.md).

Fix-4: перед первой оплатой сообщай о `dependency_review` в плане. Между волнами wait → fetch →
просмотр Max → `vif.py review-media --batch BATCH --index 0,1 --reviewer max --evidence "решение Max"`.
Технический QA не даёт разрешения на identity. Не вызывай review-media автономно и не заполняй
reviewed_by/evidence без слов Max. Для image-edit, zoom subtle и physical-hook video сначала покажи
request-preview.json, затем передай согласованный JSON через --request-review; для revision-set —
request_reviews и reference_sources в исходном запросе. Деньги согласуются отдельно. [Порядок](docs/video.md).
# Wall of text — отдельный маршрут урока 10A

Команда `wall-text` имеет отдельные ворота текста и человеческого одобрения.

Пока **под надзором Claude**, прямые команды; студия `new --media animated` ещё не подключена.
Полные правила и причины отказов — [docs/wall-text.md](docs/wall-text.md).
Без вопросов — только чтение (`brief`, `list`, `broll list/inspect/verify`) и `render/qa/album` ранее согласованного пака.
`interview`, `draft`, `review`, `pack` — с вопросом к Max перед изменением заказа. `approve`, `verdict`, `export`, `broll add` —
**с вопросом к Max**; approval/verdict только по его настоящим словам, не автоматически. Деньги и генераторы здесь отсутствуют.
Не добавлять CTA, приписки или выдуманный опыт; один абзац сохраняется точно, A/B/E удержаны до решения Max в пресете.
`us`/`our` и другие формы первого лица вне кавычек тоже требуют основания Max; регистр `US` сам по себе не обозначает
страну (нужны `U.S.`, `the US` или `US-based`). `helped us residents`, `for us residents` и начальное
`US residents can …` без `the`/точек считаются первым лицом.
`Simply sign up`/`Now download`/`Go get`/`Today, start`, `Get started`/`Join today` и другие
повелительные CTA с начала фразы дают `cta_not_allowed`; `Neighbors meet, then go get coffee` — повествование.
В паке один общий кегль для всех текстов; QA сверяет его, оформление, гарнитуры и рукописное начало по layout.json.
DOM телефона — 360 CSS px, мобильный OCR — 720 px (плотность 2×); editorial по умолчанию без рукописного шрифта.
OCR требует точных чтений строки из двух разных семей. FAIL дают: одно и то же ошибочное слово на одной позиции в двух семьях,
пропуск, дубль или вставка на одной позиции в двух семьях, повторённый избыток или потеря токена. Разные случайные прочтения
одного слова — шум. Семьи: original; x2/inv_x2; binary_x2/binary_inv_x2. Вне строк текста фактура из одной семьи (до трёх знаков
или смесь букв и цифр) — шум; слово, длинное число, `#` или токен в двух семьях — FAIL. Проверка чистого клипа `broll add` строже: там любой токен — отказ.
Ошибка любой попытки, структуры OCR или согласованности текста строки с её словами исключает PASS области и не кэшируется.
Поиск лишнего текста выполняет все
пять преобразований. При FAIL смотреть qa.json и qa-frames внутри пака; живой тест сохраняет отказавший пак в test52-results/live-failures.

```powershell
python factory.py wall-text interview --session state/wall-text/interview.json --answers '{"platform":"instagram"}'
python factory.py wall-text brief --session state/wall-text/interview.json --angle spam_calls
python factory.py wall-text draft --text "<полный текст автора>" --pattern D --angle spam_calls --source human
python factory.py wall-text review --id H173 --saved yes --read-on yes --honest yes --by critic-alex --note "<смысловое ревью>"
python factory.py wall-text approve --id H173 --by max --evidence "<дословные слова Max>"
python factory.py wall-text list
python factory.py wall-text broll add --id room01 --file assets/incoming/room.mp4 --source "<происхождение>" --by max --evidence "<решение человека>"
python factory.py wall-text broll list
python factory.py wall-text broll inspect --id room01
python factory.py wall-text broll verify --id room01
python factory.py wall-text pack --background art_00_S01_9x16 --texts H173,H174 --style box --placement center --align center --duration-s 30
python factory.py wall-text render --batch out-wall-text/WT-<hash>
python factory.py wall-text qa --batch out-wall-text/WT-<hash>
python factory.py wall-text album --batch out-wall-text/WT-<hash>
python factory.py wall-text verdict --batch out-wall-text/WT-<hash> --id H173 --value approve --by max --evidence "<слова Max после просмотра>"
python factory.py wall-text export --batch out-wall-text/WT-<hash>
```

До пяти одобренных абзацев; фон/SHA, движение, тайминг, шрифты, позиция, выравнивание и звук неизменны. Это не меняет лимит 4 в `anim`.
Все стили по умолчанию выровнены по центру; `--align left` выбирается для всего пака. Размер автоматически подбирается
в пределах пресета (не ниже 46 px), попытки сохранены в layout. Текущий расчёт — 3 слова/с, окно 8–15 с (24–45 слов).
`shadow` имеет локальную мягкую подложку; `editorial` выделяет рукописным только целое первое предложение до 18 слов.
QA сохраняет повторы OCR строк и конфликты, отдельно ищет лишний текст за пределами абзаца.
Для клипа — `--repeat loop|pingpong`, если короткий, и явно проверенный `--crop center_cover`, если нужен crop.
Отсутствие аудиодорожки — штатный режим. Технический PASS не является одобрением. Зоны Reels/TikTok пока непроверенные.
`lesson-hypothesis plan --lesson L10 --experiment texts --batch …` сравнивает полные тексты на одном фоне;
`--experiment format` — формат с контролем. Удержание и дочитывание остаются `not_measured`.


## B-roll-директор (10B)

Сначала вопрос Max, как для `ugc-story`; новые команды не включены в список без вопросов.
Процедура и JSON-контракты: [docs/broll.md](docs/broll.md). `studio new --media video` пока не подключён.
START/GO интервью запускает планирование, не оплату. Подготовка не вызывает генераторов.

```powershell
python vif.py broll interview
python vif.py broll brief --spec examples/broll53/brief.json
python vif.py broll plan --file examples/broll53/brief.json
python vif.py broll check --file out-vif/broll-plan.json
python vif.py broll revise --file out-vif/broll-plan.json --shot S01 --spec out-vif/broll-revision.json --save out-vif/broll-revised.json
python vif.py broll compile --file out-vif/broll-plan.json
python vif.py broll reference-plan --file out-vif/broll-plan.json
python vif.py broll bible-approve --file out-vif/broll-refs.json --spec out-vif/bible-decision.json
python vif.py broll reference-qa --file out-vif/broll-refs.json --node S01-START --image out-vif/start.png --spec out-vif/facts.json
python vif.py broll reference-approve --file out-vif/broll-refs.json --node S01-START --spec out-vif/asset-decision.json
python vif.py broll reference-batch --file out-vif/broll-refs.json --node S01-START
python vif.py broll request --file out-vif/broll-plan.json --shot S01 --spec out-vif/request-inputs.json
python vif.py broll clip-qa --file out-vif/broll-request.json --spec out-vif/clip-observations.json
python vif.py broll register --file out-vif/broll-clip-qa.json --spec out-vif/clip-max-decision.json --id calm-01 --by max --evidence "слова Max"
```

Кадры исполняются только штатным `factory.py gen --confirm-images N`. Видео — решение Max о точном request-preview,
котировка, отдельное go на сумму и `vif.py submit --confirm-credits N --note …`. H3/неподтверждённые режимы только preview.
Unknown не повторять. PASS не заменяет Max; регистрировать можно только конкретный просмотренный SHA.
`revise` меняет одну группу: привязку сущностей/референсов, путь действия либо камеру; старые допуски не переносятся.
Неразобранные must_show/must_avoid и отсутствующие диапазоны многофразового сценария дают HOLD и удерживают preview.
Изменение бюджета при unknown не создаёт новый батч; нужен `vif.py status` / `recover` прежней попытки.

## References (`reference …`): find, decompose, build the same kind
Full reference: [docs/reference.md](docs/reference.md). Text on a creative still comes only from the bank; a person from a reference is never copied; nothing is published.
Free, no question needed: `reference capabilities`, `reference find …`, `reference spread …`, `reference formats`, `reference format <token>`, `reference show <id>`, `reference slots <id>`, `reference template <id>`, `reference prompt <id> …`, `reference plan <id> --meaning <карточка> …`, `reference check --batch <dir>`, `reference variety …`, `reference list`.
With a question (spends cents on OpenRouter, say the sum): `reference image <file>`, `reference video <file>`, `reference take <id>`, `reference adapt <id> --angle X`, `reference compare …`.
`reference review --batch <dir> --reviewer Max --evidence "<his words>"` only right after Max's explicit words that he read the prompts, never on your own. Generation stays the usual `gen --confirm-images N` after his button.
`reference library sync` and `reference library index-runneth` refresh local copies: ask first.

## Разбор смысла: `meaning` (с 05.11.2026)

До копии образца отвечаем, почему у него такой текст и что у нас такое же. `python factory.py meaning list`, `meaning show <id>`, `meaning ask <id>`, `meaning check`, `meaning defects`, `meaning cases`, `meaning hot` без вопросов. `meaning approve`, `meaning decide`, `meaning case-add` только по словам Max. Порядок: [docs/meaning.md](docs/meaning.md).
Таблица партии по форме навыка banner-copy: `python factory.py meaning table`, в файл `--out banners.csv`.

## Копия образца: `etalon`

`python factory.py etalon list`, `etalon status <id>`, `etalon show <id>`, `etalon render <id> --direction SP`, `etalon compare <id> --direction SP`, `etalon board <id>`, `etalon variety <id>`, `etalon trends` без вопросов: это локальная сборка и чтение. `etalon new`, `take`, `base`, `base-batch`, `base-link`, `base-cut`, `base-ref`, `animate`, `approve` — только в задаче разработки под надзором Claude. Ролик без кредитов: `python vif.py vcopy text render --spec spec.json --out папка`, `vcopy text qa --file result.json`. Рисование основ идёт обычным `gen` по кнопке Max. Подробно: docs/etalon.md.
