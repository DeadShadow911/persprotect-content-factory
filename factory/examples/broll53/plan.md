## A) ЧТО Я ПОНЯЛ

- Цель: Спокойный фон под утверждённый абзац о спам-звонках
- Аудитория: Взрослые пользователи PersProtect в США
- Тема: спам-звонки
- Тон: mix
- Показать: Наблюдаемое действие без обещания результата
- Исключить: Текст, логотипы, читаемый экран, отзыв реального клиента
- Площадка / формат / клип: Meta social / 9:16 / 6 с
- Приняты умолчания для 7 полей; подготовка не разрешает расход.

## B) РЕКОМЕНДАЦИЯ ПО МОДЕЛИ И РЕЖИМУ

Модель: kling3_0; режим: T2V; архитектура: HYBRID SAFE; звук: OFF.

Простой независимый кадр с управлением первым изображением. Точность движения, границ и речи подтверждается только на готовом клипе.

Запасной путь: I2V с одобренным опорным кадром даёт больше контроля.

## C) ПОСТОЯНСТВО

- CHAR-01: Герой — синтетический демонстратор. Шоты: S03, S04, S05, S06, S07, S08, S09, S10. Каноническая строка для промптов: `one synthetic demonstrator, face outside frame unless specified`.
- PRODUCT-01: Продукт — веб-сервис, без физической упаковки. Шоты: S01, S02, S03, S04, S05, S06, S07, S08, S09, S10. Каноническая строка для промптов: `PersProtect is a web service; the phone is a prop, not the product`.
- PROP-01: Телефон — реквизит, экран нечитаем. Шоты: S01, S07, S09. Каноническая строка для промптов: `one unbranded matte dark phone with an unreadable screen`.
- LOCATION-01: Рабочее место и геометрия. Шоты: S01, S02, S03, S04, S05, S06, S07, S08, S09, S10. Каноническая строка для промптов: `a quiet desk below a plain warm neutral wall`.
- WARDROBE-01: Одежда и складки ткани. Шоты: S03, S04, S05, S06, S07, S08, S09, S10. Каноническая строка для промптов: `a plain soft grey long sleeve with natural folds`.

Единый свет слева, спокойная нейтральная палитра, естественные материалы. Направление вправо, рабочая рука правая. Источник — планируемые синтетические якоря; разрешено менять масштаб, дрейф внешности запрещён.

## D) КАРТА РЕФЕРЕНСОВ

- CHAR-01-ANCHOR: Нейтральный якорь: CHAR-01. Наследовать: постоянные признаки сущности. Игнорировать: посторонние детали. Зависимости: нет. Реальный файл и метка модели появятся после QA; сейчас это план.
- PROP-01-ANCHOR: Нейтральный якорь: PROP-01. Наследовать: постоянные признаки сущности. Игнорировать: посторонние детали. Зависимости: нет. Реальный файл и метка модели появятся после QA; сейчас это план.
- LOCATION-01-ANCHOR: Нейтральный якорь: LOCATION-01. Наследовать: постоянные признаки сущности. Игнорировать: посторонние детали. Зависимости: нет. Реальный файл и метка модели появятся после QA; сейчас это план.
- WARDROBE-01-ANCHOR: Нейтральный якорь: WARDROBE-01. Наследовать: постоянные признаки сущности. Игнорировать: посторонние детали. Зависимости: нет. Реальный файл и метка модели появятся после QA; сейчас это план.
- S01-START: Исходное состояние и композиция S01. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S02-START: Исходное состояние и композиция S02. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S03-START: Исходное состояние и композиция S03. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S04-START: Исходное состояние и композиция S04. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S05-START: Исходное состояние и композиция S05. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S06-START: Исходное состояние и композиция S06. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S07-START: Исходное состояние и композиция S07. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.
- S08-START: Исходное состояние и композиция S08. Наследовать: исходное состояние и композицию. Игнорировать: посторонние детали. Зависимости: CHAR-01-ANCHOR, PROP-01-ANCHOR, LOCATION-01-ANCHOR, WARDROBE-01-ANCHOR. Реальный файл и метка модели появятся после QA; сейчас это план.

## E) ИДЕИ B-ROLL + РИСК

- LOW [1] Телефон остаётся внизу кадра — Телефон коротко вибрирует на столе и замирает; задача: хук; T2V. Один входящий звонок обозначает отвлечение; никаких обещаний сервиса.
- LOW [0] Пустая стена над рабочим местом — Край занавески слегка шевелится у окна; задача: среда; T2V. Среда показывает место прерванной работы и оставляет место для абзаца.
- LOW [2] Вернуться к делу — Рука кладёт простой карандаш рядом с закрытым блокнотом; задача: процесс; T2V. Наблюдаемое действие синтетического демонстратора: продолжение работы, а не отзыв.
- LOW [2] Закрытая граница — Пустой конверт скользит под непрозрачную папку; задача: свойство через метафору; T2V. Снимаемая метафора ограничения видимости данных; не доказательство удаления данных.
- LOW [2] Убрать лишнее — Одна пустая карточка сдвигается из центра к краю; задача: завершение; T2V. Физическая метафора освобождения внимания; движение вправо связывает соседние вставки.
- LOW [1] Спокойный выдох — Частичный силуэт мягко опускает плечи; задача: эмоциональная реакция; T2V. Эмоциональная пауза без утверждения о личном опыте или результате PersProtect.
- MEDIUM [4] Один жест вместо суеты — Профиль человека спокойно отворачивается от телефона; задача: наблюдаемое свидетельство; T2V. Подтверждает только видимое переключение внимания; эффективности сервиса не доказывает.
- MEDIUM [4] Рука закрывает крышку — Рука медленно закрывает крышку пустой коробки; задача: переход; T2V. Геометрия и вектор вправо поддерживают склейку с карточкой; предмет остаётся реквизитом.
- MEDIUM [4] Одна спокойная прокрутка — Рука делает один scroll по нечитаемому экрану; задача: процесс; T2V. Показывает только жест работы с телефоном, а не интерфейс или физический продукт PersProtect.
- MEDIUM [4] Предмет возвращается на место — Рука ставит матовую кружку на подставку; задача: завершение; T2V. Бытовая пауза завершает сцену отвлечения; содержимое кружки не видно.

## F) ФИНАЛЬНЫЙ ШОТЛИСТ

**S01 — Телефон остаётся внизу кадра**

Задача: хук; связь с VO: без VO. Риск: 1 / LOW. T2V, 6 с, 9:16.

До: Телефон лежит экраном вниз внизу кадра. Действие: Телефон коротко вибрирует на столе и замирает. После: Телефон неподвижен в прежнем месте. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; крупный план. Пустая стена занимает верхние две трети. Мягкий свет слева, естественный вес и контакт. Кадры: S01-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S02 — Пустая стена над рабочим местом**

Задача: среда; связь с VO: без VO. Риск: 0 / LOW. T2V, 6 с, 9:16.

До: Край занавески висит у окна над рабочим столом. Действие: Край занавески слегка шевелится у окна. После: Занавеска снова неподвижна. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; общий план. Стол и большая пустая стена, занавеска слева. Мягкий свет слева, естественный вес и контакт. Кадры: S02-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S03 — Вернуться к делу**

Задача: процесс; связь с VO: без VO. Риск: 2 / LOW. T2V, 6 с, 9:16.

До: Рука держит карандаш над закрытым блокнотом. Действие: Рука кладёт простой карандаш рядом с закрытым блокнотом. После: Карандаш лежит рядом, рука неподвижна. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; средний план. Рукав и стол внизу; лицо вне кадра. Мягкий свет слева, естественный вес и контакт. Кадры: S03-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S04 — Закрытая граница**

Задача: свойство через метафору; связь с VO: без VO. Риск: 2 / LOW. T2V, 6 с, 9:16.

До: Пустой конверт наполовину выступает из непрозрачной папки. Действие: Пустой конверт скользит под непрозрачную папку. После: Конверт скрыт под папкой. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; крупный план. Конверт и край папки крупно. Мягкий свет слева, естественный вес и контакт. Кадры: S04-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S05 — Убрать лишнее**

Задача: завершение; связь с VO: без VO. Риск: 2 / LOW. T2V, 6 с, 9:16.

До: Одна пустая карточка лежит в центре участка стола. Действие: Одна пустая карточка сдвигается из центра к краю. После: Центр свободен, карточка остановилась справа. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; макро. Карточка макро, движение вправо. Мягкий свет слева, естественный вес и контакт. Кадры: S05-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S06 — Спокойный выдох**

Задача: эмоциональная реакция; связь с VO: без VO. Риск: 1 / LOW. T2V, 6 с, 9:16.

До: Плечи сидящего демонстратора слегка подняты. Действие: Частичный силуэт мягко опускает плечи. После: Плечи расслаблены и неподвижны. Запас в начале/конце: 0.6 / 0.6 с. Камера: неподвижная камера; средний план. Вид сзади через плечо, лицо вне кадра. Мягкий свет слева, естественный вес и контакт. Кадры: S06-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S07 — Один жест вместо суеты**

Задача: наблюдаемое свидетельство; связь с VO: без VO. Риск: 4 / MEDIUM. T2V, 6 с, 9:16.

До: Демонстратор смотрит вниз на перевёрнутый телефон. Действие: Профиль человека спокойно отворачивается от телефона. После: Взгляд на закрытом блокноте, губы сомкнуты. Запас в начале/конце: 0.6 / 0.6 с. Камера: медленное приближение; средний план. Частичный профиль; телефон внизу. Мягкий свет слева, естественный вес и контакт. Кадры: S07-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

**S08 — Рука закрывает крышку**

Задача: переход; связь с VO: без VO. Риск: 4 / MEDIUM. T2V, 6 с, 9:16.

До: Одна простая коробка стоит с открытой крышкой. Действие: Рука медленно закрывает крышку пустой коробки. После: Крышка закрыта; прямоугольник соответствует карточке S05. Запас в начале/конце: 0.6 / 0.6 с. Камера: медленное приближение; крупный план. Крышка крупно, закрытие вправо. Мягкий свет слева, естественный вес и контакт. Кадры: S08-START; звук: OFF. Брак: Лишний текст или логотип, Неестественный контакт, Нет свободной зоны. Запасной шот: не требуется.

## G) ПЛАН IMAGE-FIRST

1. Чистые якоря повторяющихся сущностей
2. Одобрение библии постоянства
3. Независимые ключевые кадры
4. QA и одобрение SHA каждого кадра
5. Анимация через отдельные денежные ворота

В этом примере T2V выбран явно; для I2V все перечисленные допуски обязательны.

## H) KEYFRAME IMAGE PROMPTS

SHOT S01 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one unbranded matte dark phone with an unreadable screen; a quiet desk below a plain warm neutral wall. one face-down phone rests flat on the desk. desk below a plain wall, window on the left, overcast daytime. close view of a face-down phone along the bottom edge; upper two thirds are a plain empty wall; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed. Controlled soft light and precise matte surface detail.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S02 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. a quiet desk below a plain warm neutral wall. a curtain edge hangs beside the desk. desk below a plain wall, window on the left, overcast daytime. wide view of a quiet desk and a large plain wall; curtain edge at the far left; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S03 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. one hand holds a plain pencil above a closed unmarked notebook. desk below a plain wall, window on the left, overcast daytime. medium view of a sleeve and desk below the empty wall; face outside frame; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right hand and right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed. Available-light phone capture with subtle sensor grain.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S04 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. one blank envelope lies half outside an opaque folder. desk below a plain wall, window on the left, overcast daytime. close view of one blank envelope at the edge of an opaque folder; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right hand and right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S05 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. one blank card occupies the center of a small desk area. desk below a plain wall, window on the left, overcast daytime. macro view of one blank card on a matte desk, rightward movement; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right hand and right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S06 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. a seated synthetic demonstrator holds relaxed shoulders slightly raised. desk below a plain wall, window on the left, overcast daytime. medium rear shoulder view, face and lips outside frame, plain wall above; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S07 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; one unbranded matte dark phone with an unreadable screen; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. a synthetic demonstrator looks down toward the face-down phone. desk below a plain wall, window on the left, overcast daytime. medium partial-profile view with a face-down phone low in frame; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

SHOT S08 — KEYFRAME PURPOSE: start frame

IMAGE PROMPT:
A photoreal cinematic-practical photograph. one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. one plain box stands with its lid open. desk below a plain wall, window on the left, overcast daytime. close view of a small plain box lid with rightward closing motion; natural perspective, restrained depth of field. soft window light from the left, muted warm neutrals with natural contrast. believable weight and contact, natural cloth folds and small asymmetries; subtle sensor texture, small surface wear. Keep the right hand and right screen direction. Unmarked surfaces, unreadable phone screen, empty upper wall; lips closed.

SHOT-SPECIFIC NEGATIVES: N/A

GLOBAL NEGATIVES:
no watermark, no accidental lettering, no unintended logos, no duplicated objects, no extra fingers or limbs, no fused hands, no broken anatomy, no warped product geometry, no plastic skin, no excessive beauty retouching, no CGI gloss unless requested

## I) MODEL-NATIVE VIDEO PROMPTS

SHOT / SEQUENCE S01
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one unbranded matte dark phone with an unreadable screen; a quiet desk below a plain warm neutral wall. Opening: one face-down phone rests flat on the desk; close view of a face-down phone along the bottom edge; upper two thirds are a plain empty wall. the phone makes one small vibration against the desk and settles in the same position. locked-off static camera. End with the face-down phone rests motionless below the empty wall. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S02
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve a quiet desk below a plain warm neutral wall. Opening: a curtain edge hangs beside the desk; wide view of a quiet desk and a large plain wall; curtain edge at the far left. the curtain edge shifts gently once in a small draft. locked-off static camera. End with the curtain hangs still beside the unchanged empty wall. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S03
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: one hand holds a plain pencil above a closed unmarked notebook; medium view of a sleeve and desk below the empty wall; face outside frame. the hand lowers the pencil onto the desk next to the notebook. locked-off static camera. End with the pencil rests beside the notebook and the hand is still. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S04
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: one blank envelope lies half outside an opaque folder; close view of one blank envelope at the edge of an opaque folder. one hand slides the envelope straight under the folder. locked-off static camera. End with the envelope rests hidden under the folder. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S05
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: one blank card occupies the center of a small desk area; macro view of one blank card on a matte desk, rightward movement. one hand slides the card to the right edge. locked-off static camera. End with the desk center is empty and the card remains at the right edge. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S06
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: a seated synthetic demonstrator holds relaxed shoulders slightly raised; medium rear shoulder view, face and lips outside frame, plain wall above. the shoulders lower gently with one quiet breath. locked-off static camera. End with the shoulders remain relaxed and still. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S07
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; one unbranded matte dark phone with an unreadable screen; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: a synthetic demonstrator looks down toward the face-down phone; medium partial-profile view with a face-down phone low in frame. the demonstrator turns their gaze toward a closed notebook. one slow push forward. End with the demonstrator looks at the notebook with lips closed. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music; visible lips remain completely closed. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

SHOT / SEQUENCE S08
MODEL: kling3_0
MODE: T2V
DURATION / ASPECT: 6s / 9:16
REFERENCES: N/A — inputs pending for image-first
NATIVE AUDIO: OFF

VIDEO PROMPT:
9:16 photoreal video, 6 seconds, one continuous shot with no cuts.  Preserve one synthetic demonstrator, face outside frame unless specified; a quiet desk below a plain warm neutral wall; a plain soft grey long sleeve with natural folds. Opening: one plain box stands with its lid open; close view of a small plain box lid with rightward closing motion. one hand closes the lid slowly toward the right. one slow push forward. End with the lid rests closed, its rectangular edge matches the card in S05. Start with 0.6s of stable material and end with 0.6s of stable material. soft window light from the left, muted warm neutrals with natural contrast; natural perspective, restrained depth of field; believable weight and contact, natural cloth folds and small asymmetries. Silent picture only. No generated audio, speech or music. No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

HARD CONSTRAINTS:
No lettering, logos, watermarks, extra people or extra objects. Keep the screen unreadable.

Монтаж: сохранить устойчивый вход и выход; стык пока не проверен.

## J) МОНТАЖНАЯ СХЕМА

- S01: хук; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S02: среда; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; можно убрать.
- S03: процесс; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S04: свойство через метафору; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S05: завершение; склейка по форме/движению; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S06: эмоциональная реакция; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S07: наблюдаемое свидетельство; спокойная выдержка; полезный участок 0.6–5.4 с; звук удалить; опорная вставка.
- S08: переход; склейка по форме/движению; полезный участок 0.6–5.4 с; звук удалить; можно убрать.

Переход вправо: S05 → S08. Для фона выбран S01. Чистый конец не доказывает цикл; повтор/pingpong выбирается отдельно.

## K) QC И RETRY LADDER

Структурная самопроверка PASS: бриф/режим, постоянство, нагрузка, физические состояния, звук, монтаж, текст/UI. Это не оценка готового видео.

- Плывёт предмет или герой: Проверить привязку одного опорного файла; остальные признаки сохранить.
- Лишний жест или неверный контакт: Упростить только путь одного движения; оставить начало и конец.
- Дрожит камера или занята зона абзаца: Заменить движение на неподвижную камеру; сохранить свет и реквизит.

Упрощать сначала движение или камеру. Сохранить успешные якоря, точную речь, свободную зону и чистый кадр. Менять одну группу параметров; повторная оплата требует нового решения.

## L) ЧТО МОЖНО ПРИСЛАТЬ ДАЛЬШЕ

- Какие ограничения обязательны: лица, текст, речь, предметы?
