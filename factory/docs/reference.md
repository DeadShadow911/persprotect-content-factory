# Референсы: найти, разобрать, собрать такой же

Запрос Max 03.11.2026: завод должен находить референсы для статики и видео и раскладывать любую картинку и ролик по чёткой структуре для промпта. Образец — Runneth и открытая библиотека видов `alyshadotmd/visual-formats`, которую он показывает на `runneth.com/alysha/visual-formats`.

Команды — из папки `factory/`. Код: `reference.py`, `reference_adapt.py`, `reference_card.py`, `reference_prompt.py`, `reference_vision.py`, `reference_measure.py`, `reference_video.py`, `reference_video_prompt.py`, `reference_find.py`, `reference_make.py`, `reference_compare.py`, `reference_library.py`. Тексты для моделей: `presets/reference_card.md`, `presets/reference_video.md`, `presets/reference_adapt.md`; настройки — `presets/reference.json`; наша оценка видов — `presets/reference_formats.json`.

## Весь путь

```powershell
python factory.py reference capabilities
python factory.py reference find --media image --query "sms from a bank" --direction "Скам и SMS" --sheet out/refs.html --save out/refs.json
python factory.py reference take --from-file out/refs.json --top 3 --max-cost 0.1
python factory.py reference show 17894fd2
python factory.py reference slots 17894fd2
python factory.py reference template 17894fd2
python factory.py reference plan 17894fd2 --hook H001 --cta "Take the free check" --adapt --meaning goodrx_trending
python factory.py reference review --batch out/AIF-20261103-001 --reviewer Max --evidence "Max прочитал промпт в чате 03.11"
python factory.py reference check --batch out/AIF-20261103-001
python factory.py gen --batch out/AIF-20261103-001 --confirm-images 1
python factory.py reference compare --batch out/AIF-20261103-001
python factory.py reference variety --batch out/AIF-20261103-001
```

Отдельные шаги:

```powershell
python factory.py reference image путь/к/картинке.png --source "own:пример" --max-cost 0.05
python factory.py reference video путь/к/ролику.mp4 --source "own:пример" --max-cost 0.15
python factory.py reference list
python factory.py reference adapt 17894fd2 --angle spam_calls
python factory.py reference prompt 17894fd2 --hook H001 --cta "Take the free check" --adapt
python factory.py reference library sync
python factory.py reference library index-runneth
python factory.py reference formats --fit yes
python factory.py reference format post-it
python factory.py reference spread --media image --direction "Спам-звонки" --sheet out/spread.html
```

Деньги: разбор платный, но копеечный: около 1 цента за картинку и 1–3 цента за ролик (OpenRouter, журнал `state/reference/spend.jsonl`, лимит `--max-cost`). Повторный разбор того же файла не тратит. Поиск, шаблон, план, проверка и `variety` бесплатны. `gen` тратит подписку ChatGPT и только по `--confirm-images N` после согласия Max. Этот маршрут не ходит в Higgsfield и не тратит кредиты.

## Где ищет

`reference find --source …`:

| Источник | Что это | Сколько на 03.11 |
|---|---|---|
| `adradar` | база конкурентов, разобранные креативы с Форматом, Направлением, Углом и сроком показа | 3 205 |
| `own` | наши креативы, от 2 покупок | 26 |
| `refs` | реестр референсов завода | 413 |
| `cards` | уже разобранные карты | сколько разобрали |
| `library` | примеры библиотеки видов, после `reference library sync` | 500 |
| `runneth` | сохранённая копия библиотеки Runneth, после `reference library index-runneth` | 53 371 |

`--source all` — первые четыре, `--source everything` — все шесть. Запрос `--query` ищет по смыслу в тексте и речи. Выдача разнообразна: не больше `--per-brand` от бренда и `--per-format` одного вида, почти одинаковые файлы отбрасываются. Рядом с каждым — факты: сколько дней держат показ, сколько копий, покупки. Прибыль конкурентов никто не знает, поэтому слова «работает» здесь нет.

`reference spread --media image --direction "Спам-звонки" --sheet out/spread.html` — метод Max от 03.11: одна боль, много видов; по каждому подходящему виду показывает примеры из библиотеки, базы конкурентов и Runneth.

`reference formats`, `reference format post-it` — справочник видов: как распознать, как собрать, ограничения по длине, что проверить. Виды, которым нужен физический товар, отмечены и из выдачи убраны (`presets/reference_formats.json`, `--any-fit` вернёт). Слово «вид» здесь — токен библиотеки, это не один из 39 Форматов проекта.

## Что в карте

Для картинки `reference image <файл>` (или `reference take`) сохраняет в `state/reference/cards/<id>.json`:

- **Вид и как сделано:** носитель, что имитирует, вид из библиотеки.
- **Компоновка:** куда падает взгляд, путь глаза, области в процентах.
- **Человек, место, камера, свет, цвет** (цвета измерены по пикселям, а не со слов модели).
- **Каждый блок текста:** дословно, шрифт, цвет, область, размер.
- **Стратегия:** стадия осведомлённости, боль, механика, почему останавливает.
- **Проверки:** сколько слов распознавания нашлось в карте, сколько областей сохранилось; ответ модели хранится рядом.

Для ролика `reference video <файл>` режет на сцены машиной, вынимает кадры (в первых 3 секундах чаще), читает текст с экрана и речь, и модель описывает каждую сцену: план, ракурс, движение камеры, действие, как выглядит текст, зачем сцена. Время сцен считает машина, модели его не доверяем. Подсказка показывает ближайший маршрут завода (`ugc_talking_head_ui_sandwich` и другие).

## Промпт

Текст с референса в промпт не попадает. Туда не попадают бренды, логотипы, значки магазинов, люди (всегда «новый взрослый»), цены и проценты с референса; возраст героя младше 45 меняется на наш. Свободный текст модели считается недоверенным: каждая строка проверяется тем же детектором видимого текста, что и в воротах генератора. Слова на картинке — только из банка хуков или по точному одобрению Max (`--approved-copy`).

- `reference adapt` и флаг `--adapt` — перевод идеи на наш продукт: дешёвая текстовая модель переписывает описание кадра под нашу боль (доска с зачёркнутым звонящим телефоном вместо зачёркнутой банки), около 0,1 цента. Без него чужой товар просто заменяется объектом по Направлению (`heroes`), и сочетание может выйти странным. Новый текст на креатив этот шаг не добавляет, ответ проходит те же проверки.
- `reference template` — структура без слов, с дырками «до N слов»: видно, что нужно написать.
- `reference prompt` — готовый промпт с банковскими словами. Для ролика это пачка по клипам: промпт первого кадра и промпт движения под модель (`--video-model kling3_0`, `seedance_2_0`), длительность по числу слов.
- В ролике экранные сцены — неподвижные вставки без генератора, подписи — при монтаже: новый текст генераторы портят.
- Если текст длиннее референса, размер букв уменьшается; `too_long` и пустые места показываются в конце вывода.

## Партия и проверки

`reference plan` требует `--meaning <карточка>`, одобренную человеком, или `--no-meaning "причина"` (см. [meaning.md](meaning.md)) и пишет обычный батч `reference_copy`. Дальше всё как у любой статики: `reference review` (человек прочитал точные промпты, агент не может), `reference check` (те же проверки, что перед отправкой, без отправки), `gen`, `textcheck`, `album`, `verdict`, `export`. `--with-ref R281` прикладывает сам референс как образец раскладки: только из реестра, только роль `layout`.

`reference compare` — техническая сверка результата с референсом, не одобрение. Разбирает новую картинку так же и сравнивает: вид, композицию, план, цвета, области, места текста; итог 0–100 и список отличий простыми словами. Запирает (`blocked`) три случая: на картинке слова референса, чужой бренд, почти копия.

`reference variety` — против «слишком одинаковые креативы» (жалоба Max 02.11): бесплатно по пикселям находит картинки с одним каркасом. Порог 0,68 подобран глазами на статиках 100: у пар с одним каркасом 0,70–0,89.

## Что считать правдой

- Зрение: `deepseek/deepseek-v4-flash-vision-exp` через OpenRouter, запасной путь `--backend codex`. Модель экспериментальная, карта может ошибаться; смотреть `checks` и `warnings`.
- У репозитория `alyshadotmd/visual-formats` нет лицензии: всё лежит локально в `state/`, не в git, наружу не публикуется. Чужие рекламы — только чтобы посмотреть.
- Сверка и разнообразие не говорят, будет ли реклама продавать. Это знает только тест.

## Рядом: `matrix`

`factory.py matrix` (соседняя работа 03.11, [statics.md](statics.md)) идёт от готовых рецептов и банка из 113 форматов Runneth: боль или формат размножается по нашим Направлениям и Углам. `reference` идёт от конкретного файла: берёт любую картинку или ролик и раскладывает его на части. Нашли в `reference find` или `reference spread` формат, который хочется размножить, — дальше можно и `matrix multiply`, если для него есть концепт.

## Код и тесты

`python -m unittest factory.tests.test_reference_card factory.tests.test_reference_prompt factory.tests.test_reference_measure factory.tests.test_reference_cli factory.tests.test_reference_video factory.tests.test_reference_video_prompt factory.tests.test_reference_find factory.tests.test_reference_make factory.tests.test_reference_compare factory.tests.test_reference_library factory.tests.test_reference_adapt`
