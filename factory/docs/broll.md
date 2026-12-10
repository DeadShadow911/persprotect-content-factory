# B-roll-директор — урок 10B

`vif.py broll` готовит независимые вставки, ключевые кадры, модельные промпты и точный request-preview.
Подготовка бесплатна и не вызывает генератор. Вход через студию отложен следующей частью BRIEF-53.
Hermes спрашивает разрешение на команды этой линии, как для `ugc-story`; START/GO в интервью означает только начало планирования.

Из `factory/`, UTF-8:

```powershell
python vif.py broll interview --save out-vif/broll-interview.json
python vif.py broll interview --file out-vif/broll-interview.json --answer START --spec examples/broll53/brief.json --save out-vif/broll-interview.json
python vif.py broll brief --spec examples/broll53/brief.json --save out-vif/broll-brief.json
python vif.py broll plan --file out-vif/broll-brief.json --save out-vif/broll-plan.json --report out-vif/broll-plan.md
python vif.py broll check --file out-vif/broll-plan.json
python vif.py broll compile --file out-vif/broll-plan.json --save out-vif/broll-prompts.json
```

Первый ответ интервью дословно взят из FIRST RESPONSE вложения урока. Ответы из состояния, контекста `--spec`
и новой реплики объединяются; известное не спрашивается. WAIT удерживает интервью. После содержательного ответа
не нужен START. Максимум три существенных уточнения. Свободный русский текст сохраняется; полная управляемая
анкета задаётся JSON с 17 полями: `topic`, `objective`, `audience`, `platform`, `model`, `interface`, `mode`,
`architecture`, `script`, `audio`, `entities`, `references`, `must_show`, `must_avoid`, `tone`, `style_references`, `experiment`.
Сложные ответы на вопросы о модели/архитектуре оператор переводит в перечисленные значения JSON, сохраняя исходную реплику.

Умолчания: AUTO, HYBRID SAFE, 10 идей → 8 шотов, 6 секунд, social → 9:16, прочее → 16:9.
Модульные наборы содержат 6–12 вставок, HYBRID — 6–10; HERO SEQUENCE требует явной причины, одной генерации
8–15 с и простого fallback. В `sequence` задаются начало/длительность, действие, состояния, камера и новая информация каждого шота.
Сырой риск считается по трём шкалам 0–3 и шести булевым надбавкам; безопасный состав считается по сырому риску.
Для 8 шотов: минимум 5 LOW, максимум 2 MEDIUM и 1 HIGH. Для 10–12: 60–75% LOW, 20–35% MEDIUM, максимум 1 HIGH;
целые количества и сумма проверяются. Каждый HIGH имеет отдельный fallback с той же монтажной задачей.

`must_show` / `must_avoid` принимают строки из поддержанного словаря или JSON-списки значений.
Для `must_show`: `observable_action`, `sealed_blue_folder` (также `A sealed blue folder.`).
Синяя запечатанная папка меняет физическое состояние и композицию S04, попадает в начальный/конечный image prompt
и в video prompt. Если обязательного объекта нет в выбранных шотах, `check` отказывает.
Для `must_avoid`: `phones`, `hands`, `people`, `text`, `unapproved_text`, `logos`, `readable_screen`, `real_testimonial`.
Например, `No phones, hands or people anywhere.` распознаётся как три запрета. Текущий набор с телефоном и руками
отклоняется с номерами конфликтующих шотов: оператор должен передать совместимые `ideas`.
Число шотов и требования к истории ради запрета молча не сокращаются. Запреты включаются в image/video prompts и негативы.
Проверяются положительные описания шотов/сегментов, сущностей, всех `visual`-настроек и инструкций компиляторов:
`must_avoid=["text"]` отвергает обычное `text`, а `must_avoid=["logos"]` — логотипы в `visual.light` и других полях.
Противоречие даёт FAIL и блокирует подготовку; служебные запреты `No lettering…` и нечитаемый экран (`unreadable`) допустимы.
Нераспознанное обязательное условие сохраняется дословно, даёт **HOLD**, перечисляется в A/K отчёта,
удерживает preview и запрещает подготовку как видео, так и изображений. Оно никогда не считается выполненным по одному факту сохранения строки.

Для многофразового сценария задайте `script_spans:{"S01":[0,23],...}`: нумерация символов Python с нуля,
правая граница не включается. Диапазон должен ссылаться на точную непустую часть `script`; `script_phrase`
получается срезом исходной строки. Полный многофразовый текст вместо конкретной фразы отвергается.
Без карты для каждого выбранного шота план остаётся HOLD с перечислением шотов; автоматического смыслового сопоставления нет.
Оператор проверяет уместность связей. Поэтому L10.137 — `partial`. Одно предложение по умолчанию можно связать целиком.

Пресет содержит конкретные сцены рабочего места для направления «спам-звонки». Для другой темы оператор передаёт
свои содержательно проверенные `ideas`, с исходным состоянием, действием, контактом, концом, композицией,
монтажной функцией и оценками сложности. Количество, теги и формальная связь с тезисом не доказывают уместность идеи.
Человеческий отчёт A–L отделяет пояснения, английские промпты и вопросы. Речь сохраняется дословно;
любой рекламный текст проходит существующий банк/точное одобрение Max. Синтетический герой не выдаётся за клиента.

## Профиль фона wall-text

`purpose=wall_text_background`: только немой чистый фон, без логотипов и надписей, без речи и музыки;
телефон нечитаем, PersProtect остаётся веб-сервисом. Предпочтительный шот S01 — телефон внизу кадра,
одна слабая вибрация, неподвижная камера, свободная верхняя зона. Начальный и конечный запас — по 0,6 с.
Повтор и pingpong не обещают бесшовность. Длинный wall-text требует явного решения о повторе и отдельной проверки стыка.

## Референсы и подписка

```powershell
python vif.py broll reference-plan --file out-vif/broll-plan.json --save out-vif/broll-refs.json
python vif.py broll reference-batch --file out-vif/broll-refs.json --node CHAR-01-ANCHOR --out out-vif/broll-images --state state-vif/broll-images
python factory.py gen --batch out-vif/broll-images/<batch> --confirm-images 1
python vif.py broll reference-qa --file out-vif/broll-refs.json --node CHAR-01-ANCHOR --image out-vif/anchor.png --spec out-vif/observations.json --save out-vif/anchor-qa.json
python vif.py broll reference-approve --file out-vif/broll-refs.json --node CHAR-01-ANCHOR --spec out-vif/asset-decision.json --save out-vif/broll-refs.json
python vif.py broll bible-approve --file out-vif/broll-refs.json --spec out-vif/bible-decision.json --save out-vif/broll-refs.json
```

Команду `gen` выполнять только после отдельного решения Max о квоте, в этой задаче она не запускалась.
Подтвердите только нужные якоря, затем библию этого набора и START/END конкретного шота.
Зависимости берутся из `continuity.entities[].shots`. S01 требует PROP и LOCATION; CHAR и WARDROBE для него не нужны
и к его запросу изображения не прикладываются. Роли каждого вложения явно перечислены в промпте.
Библия сохраняет `bible_anchors` — одобренный набор. Для шота вне этого набора нужны его якоря и новое согласование библии.
Изменение области согласования требует повторного согласования зависимых кадров. Нельзя одобрить ключевой кадр раньше зависимостей.
Нет собственного исполнителя изображений: `reference-batch` создаёт обычный ChatGPT-батч, 0 кредитов, со штатным журналом.
Повтор команды возвращает тот же батч. 16:9 и другие неподдержанные подпиской форматы отказывают до подготовки батча:
нужен уже имеющийся подходящий кадр либо отдельно согласованный путь; платная модель молча не подставляется.

Наблюдение кадра: `{"sha256":"…","facts":{"anatomy":"correct","contact":"plausible","continuity":"consistent","screen":"unreadable","free_zone":"clear","lips":"closed","logos":"absent"}}`.
Факты фиксирует просмотревший фактический файл оператор. PNG декодируется, размер/формат и OCR проверяются отдельно.
`asset-decision.json`: `file`, `qa_file`, `origin:{source:"own:…",evidence:"…"}`,
`approval:{reviewer:"max",verdict:"approved",sha256:"SHA PNG",evidence:"слова Max"}`.
Для библии `sha256` вычисляется `broll_refs.bible_sha(graph)` по библии и имеющимся одобренным якорям; решение того же формата.
Технический PASS не создаёт человеческое одобрение. Изменение кадра, QA, библии или зависимости отзывает допуск.

Каждый внешний референс имеет стабильный `REF-IMG/VID/AUD-NN`, одну роль, `preserve`, `ignore`, причину и список шотов.
H3: до 9 изображений, 3 видео, 3 аудио, 12 всего; суммарно видео ≤15 с и аудио ≤15 с. Audio-only запрещён.
Seedance использует локальную HF-схему: 9 изображений **включая start/end**, 3 видео, 3 аудио, 12 файлов, не audio-only.
Назначение роли не доказывает соблюдение моделью. UGC-ограничения на image-only не меняются.

## Request-preview и денежные ворота

```powershell
python vif.py broll request --file out-vif/broll-plan.json --shot S01 --spec out-vif/request-inputs.json --out out-vif/broll-video --save out-vif/broll-request.json
```

Для I2V `request-inputs.json` содержит `reference_graph`, `plan_file`, `budget_credits`; для FL2V нужны одобренные START и END.
Явный `mode=T2V` создаёт запрос без изображений, только если схема допускает этот вход. Контроль постоянства ниже.
Без `--save` команда только печатает preview; с `--save` создаёт обычный VIF-батч и файл review.
В preview видны точный payload, SHA файлов, роли и хеш B-roll-контракта. Цена неизвестна (`null`), отправки нет.
Max читает весь запрос, затем его точное решение переносится в `request_review` из preview (`reviewed_by=max`, `evidence`).
Повтор `request` с этим review использует прежний журнал; редактировать review после отправки/unknown нельзя.
Ключ запроса учитывает план, модель, промпт, медиа и параметры; бюджет и оболочка review в ключ не входят.
`unknown` / `submitting` и ещё выполняющиеся `pending` / `queued` / `in_progress` запрещают повторную подготовку даже при изменении бюджета: команда по-русски направляет
к `vif.py status` / `recover`. Поиск учитывает и прежние батчи с ключом, включавшим бюджет, в том же каталоге `--out`.
Правило общее для `broll request`, `vif.py model-plan` и финальной проверки перед отправкой: повтор находит прежний журнал,
а другой батч с той же идентичностью не отправляется. После разрешения исхода планирование возвращает прежний батч.
Для восстановления сохраняйте прежний `--out`: перенос журнала в другой каталог этим адаптером не выполняется.
Лимит проверяется отдельно: иной бюджет у существующего батча отклоняется, сумма автоматически не повышается.

Далее только штатная последовательность: получить актуальную котировку → показать сумму Max → его отдельное «go» →
`python vif.py submit --batch out-vif/broll-video/<batch> --confirm-credits N --note "точные слова Max о сумме"`.
Исполнитель повторяет котировку и финальную проверку; цена выросла, нет review, лимита/леджера или согласия — create не вызывается.
Unknown/timeout удерживает попытку, требуется восстановление статуса, новый create не разрешается.

Kling 3.0 single T2V/I2V/FL2V опирается на датированный локальный снимок; фактическую схему исполнитель проверяет ещё раз.
Seedance single T2V/I2V/FL2V использует сохранённую схему. H3, Kling Omni/Custom/Elements, `kling_o3_flf`,
универсальный режим, native label previews и прямой edit/continuation не отправляются этим маршрутом.
H3 не заменяется другой моделью. Промпты H3 сохраняют точные поля, префиксы и timestamps; это не доказательство работы сервиса.

Seedance включает композицию и свободную зону в CAMERA и в таймлайн. Каждый сегмент получает собственную камеру,
в том числе при смене static → push; необязательный `sequence[].framing` уточняет композицию сегмента.
Kling I2V/FL2V использует отдельный компилятор: первый кадр → сохраняемые свойства → движение → камера → звук → ограничения.
Он не пересказывает начальную сцену, свет и композицию: они проверяются на ключевом кадре.
FL2V задаёт завершение у End Frame; T2V сохраняет описание сцены. Эти структуры сверены с локальными гайдами Kling (§3 I2V)
и Seedance (§3–4, §6), без обращения к сервисам.

## Исправление одной группы

```powershell
python vif.py broll revise --file out-vif/broll-plan.json --shot S01 --spec out-vif/broll-revision.json --save out-vif/broll-revised.json
```

`broll-revision.json`: `{"group":"camera","changes":{"camera":"static"}}`.
Лестница исполнима через ту же команду: `identity/reference mapping` принимает `entities` и/или `references` (полные списки
с прежними ID, ролями, источниками, SHA и картой шотов); `action path` — `initial`, `action`, `end`, `contact`;
`camera` — одно имя из пресета. Доступны также `lighting/style` (`visual`), `timing` (`duration`), `audio/dialogue`.
Смешивать поля разных групп нельзя. Новая привязка сущности меняет библию/промпты, сохраняя физические действия,
камеру, тайминг и звук. Новый план не переносит request review, одобрения библии и кадров; старый граф к нему не подходит.
L10.140 проверяется фактическими revision всех трёх групп, включая отказ смешанной правке и устаревшему review.

## Клип и регистрация

```powershell
python vif.py broll clip-qa --file out-vif/broll-request.json --spec out-vif/clip-observations.json --save out-vif/broll-clip-qa.json
python vif.py broll register --file out-vif/broll-clip-qa.json --spec out-vif/clip-max-decision.json --id spam-calm-01 --by max --evidence "точные слова Max"
```

`clip-observations.json`: `batch`, `index`, `file`, `observations:{sha256,by,evidence,checks,stable_start_s,stable_end_s,spoken_text}`.
Все `checks` должны быть true: `full_clip_viewed`, `physics`, `anatomy`, `continuity`, `free_zone`, `no_text_or_logos`,
`no_extra_speech`, `closed_lips`. Длительности устойчивых границ измеряются при полном просмотре отдельно от плановых чисел.
Для немого кадра без лица (`face_free: true`) фраза про губы в запрос не идёт: она только подсказывает модели дорисовать человека. При закадровом голосе фраза остаётся.
Машина сверяет request/job/SHA, полное декодирование, фактическую длительность, аудиодорожки, семь OCR-выборок
с пятью обязательными попытками каждой. Ошибка любой OCR-попытки — отказ. Между выборками текст может быть пропущен, поэтому нужен полный просмотр.
При длинном целевом монтаже укажите `target_duration`; короткий клип требует явного `repeat=loop|pingpong`.
Для repeat/crop необходим `usage_decision` Max с SHA, точными `repeat`/`crop`, и `observations.seam=reviewed` для повтора.

`clip-max-decision.json` — отдельное решение Max с SHA клипа, `reviewer=max`, `verdict=approved`, `evidence`, совпадающим с `--evidence`.
Мост повторяет QA и вызывает реализацию существующей команды `factory.py wall-text broll add`; реестр вручную не пишет.
Повторная инспекция сравнивает устойчивые доказательства: SHA клипа/кадров/OCR-вариантов, результаты и статусы OCR,
метаданные, происхождение запроса и наблюдения. Исключены только `inspection.samples[].ocr.ocr_attempts[].image` —
пути временных PNG. Подмена клипа, текста, статуса или SHA по-прежнему запрещает регистрацию.
Результат используют как `--background broll:spam-calm-01`. Поведение прочих вызовов add не изменено.
Одобрение фона не одобряет итоговый wall-text: его render/QA/verdict остаются обязательными.
