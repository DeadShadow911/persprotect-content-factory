"""Plain-Russian card for Max in Telegram (Claude, 08.10.2026).

Max 08.10: the explore card Hermes sent ("object_phone · S30 · dark_dramatic …") was unreadable. `studio card --telegram`
prints a ready message: what the test is and why, every picture in human words (who, where, which look, the exact
ad text), price, time and what to answer. Hermes forwards it verbatim. Only labels change; the ad text is the card's own.
"""
from __future__ import annotations

PERSONA_RU = {
    None: 'без людей', 'woman_55': 'женщина ~55 лет', 'man_48': 'мужчина ~48 лет', 'mom_38': 'мама ~38 лет',
    'grandpa_68': 'дедушка ~68 лет', 'woman_29': 'девушка ~29 лет', 'dad_52': 'отец ~52 лет', 'widower_62': 'вдовец ~62 лет',
    'grandma_74': 'бабушка ~74 лет', 'exposure_woman_75': 'женщина ~75 лет', 'exposure_man_75': 'мужчина ~75 лет',
    'exposure_woman_40_50': 'женщина 40–50 лет', 'exposure_man_40_50': 'мужчина 40–50 лет',
    'care_daughter_mother': 'дочь с пожилой мамой', 'care_daughter_father': 'дочь с пожилым отцом',
    'care_son_mother': 'сын с пожилой мамой', 'care_son_father': 'сын с пожилым отцом',
}
STYLE_RU = {
    'iphone_ugc': 'как снято на телефон', 'editorial': 'студийный портрет', 'dark_dramatic': 'тёмный драматичный свет',
    'flat_illustration': 'рисованная иллюстрация', 'screenshot_ui': 'как скриншот приложения', 'flash_lit': 'резкая вспышка',
    'cinematic': 'как кадр из кино', 'vintage_film': 'старая плёнка', 'studio': 'студийная съёмка',
    'natural_daylight': 'естественный дневной свет', 'editorial_magazine': 'журнальный портрет',
    'archetype:stylized': 'стилизованный рисованный герой',
}
SCENE_RU = {
    'S01': 'телефон экраном вниз на рассвете', 'S02': 'телефон экраном вверх, недели спустя', 'S03': 'стопка неизвестных звонков',
    'S04': 'телефонный справочник и планшет', 'S05': 'бумаги «сделай сам»', 'S06': 'календарь ежемесячной перепроверки',
    'S07': 'спокойная помощь за ноутбуком', 'S08': 'табличка на крыльце и звонящий телефон', 'S09': 'иллюстрация запроса на удаление',
    'S10': 'в ожидании врача', 'S11': 'кухня: звонящий против героя', 'S12': 'признание по телефону', 'S13': 'список того, что уже пробовали',
    'S14': 'резкое уведомление', 'S15': 'новый дом, незнакомый звонок', 'S16': 'один номер через десятилетия',
    'S17': 'пределы списка Do Not Call', 'S18': 'типографика: блокировка против источника', 'S19': 'дома со смартфоном',
    'S20': 'дома со смартфоном', 'S21': 'взрослый ребёнок и родитель за столом', 'S22': 'редакционная карточка с закрытыми данными',
    'S23': 'домашнее фото во весь кадр',
}
RATIO_RU = {'1:1': 'квадрат', '4:5': 'вертикаль 4:5', '9:16': 'вертикаль 9:16 (Stories/Reels)'}
ANGLE_RU = {'spam_calls': 'спам-звонки', 'data_brokers': 'сайты, которые продают ваши данные', 'identity_theft': 'кража личности',
            'scammers': 'мошенники', 'fake_sites': 'фейковые сайты и SMS', 'leaks': 'утечки данных'}
SECONDS_PER_IMAGE = 80   # ChatGPT by subscription, sequential (measured 06.10)


def _hook(text):
    """studio.full_copy() gives [(slot, text), …]; return the hook line."""
    for pair in text or []:
        if isinstance(pair, (list, tuple)) and len(pair) == 2 and pair[0] == 'hook':
            return pair[1] or ''
    return ''


def telegram(card, presets, angle=None):
    """card: studio_explore.card(); presets: factory presets (for profile and scene labels)."""
    profiles = {p['id']: p for p in presets.get('visual_profiles', [])}
    scenes = presets.get('scenes', {})
    elements = card['elements']
    sample = card.get('sample', {}).get('items', [])
    topic = ANGLE_RU.get(angle, angle or 'PersProtect')
    out = [f"🧪 Тест-заказ {card['order']}: {len(elements)} разных рекламных картинок",
           f"Тема: {topic}.",
           "Зачем: все картинки нарочно разные — разные люди, места и стиль. Так увидим, что цепляет, вместо одного и того же.",
           "", "Картинки:"]
    for n, el in enumerate(elements, 1):
        prof = profiles.get(el.get('profile'), {}).get('label_ru') or el.get('profile') or ''
        scene = SCENE_RU.get(el.get('scene')) or (scenes.get(el.get('scene')) or {}).get('label') or ''
        look = STYLE_RU.get(el.get('effective_render')) or STYLE_RU.get(el.get('style')) or el.get('style') or ''
        who = PERSONA_RU.get(el.get('persona'), el.get('persona') or 'без людей')
        mark = ' ← в образце' if el['id'] in sample else ''
        subject = who if el.get('persona') else 'без людей'
        if not el.get('persona') and 'без людей' in prof.lower():
            subject = ''
        place = ', '.join(x for x in (subject, scene.lower()) if x)
        out.append(f"{n}. {prof}: {place}; {look}; {RATIO_RU.get(el.get('ratio'), el.get('ratio'))}{mark}")
        out.append(f"   Надпись: «{_hook(el.get('text'))}»")
    rest = card.get('pack', {}).get('images', max(0, len(elements) - len(sample)))
    minutes = max(1, round(len(sample) * SECONDS_PER_IMAGE / 60))
    out += ["", "💸 Стоимость: 0 ₽ — генерация по подписке ChatGPT, кредиты Higgsfield не тратятся.",
            f"▶️ Что дальше: ответь «утверждаю» — сделаю первые {len(sample)} (отмечены выше), это ≈{minutes} мин, и пришлю альбом."
            + (f" Посмотришь — решишь, делать ли остальные {rest}." if rest else ""),
            "✋ Не нравится что-то — напиши номер и что поменять (например: «убери 2» или «в 5 другого героя»)."]
    return '\n'.join(out)
