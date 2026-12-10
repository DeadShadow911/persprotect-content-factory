"""Static ratios of the lesson routes (lessons 5 and 7). Meta feed and Stories (1:1, 4:5, 9:16) are the factory's base inventory;
2:3 (editorial infographic) and 16:9 (landscape banner) were added by Max on 19.10.2026 for the lesson routes only.

A ratio is usable only where the renderer can produce it exactly: the local Chromium render draws any canvas; Nano Banana 2 / Pro
take both as `aspect_ratio` (Higgsfield facts 08.10.2026); ChatGPT image generation draws 2:3 natively (1024×1536) but no wider than
3:2, so 16:9 is refused there with the reason instead of being cropped silently.
"""
BASE = {'1:1': (1080, 1080), '4:5': (1080, 1350), '9:16': (1080, 1920)}
EXTRA = {'2:3': (1080, 1620), '16:9': (1920, 1080)}
ALL = dict(BASE, **EXTRA)
DECISION = 'Max 19.10.2026: «разрешаю» — 2:3 и 16:9 для маршрутов уроков 5 и 7'
GENERATORS = {'chatgpt_imagegen': {'1:1', '4:5', '9:16', '2:3'},
              'nano_banana_pro': set(ALL), 'gpt_image_2': set(BASE), 'local_chromium': set(ALL)}
BOARD = {'3:2': (1536, 1024)}  # Lesson-8 contact sheet; native subscription landscape.
GENERATORS['chatgpt_imagegen'].add('3:2')


def dims(ratio):
    if ratio in BOARD:
        return BOARD[ratio]
    if ratio not in ALL:
        raise ValueError('ratio must be one of ' + ', '.join(ALL))
    return ALL[ratio]


def check(model, ratio):
    """Refuse a ratio the chosen renderer cannot produce exactly."""
    dims(ratio)
    ok = GENERATORS.get(model)
    if ok is not None and ratio not in ok:
        raise ValueError(f'{model} cannot render {ratio} exactly (' + ('ChatGPT image generation is at most 3:2 wide' if model == 'chatgpt_imagegen'
                                                                       else 'not in its captured aspect ratios') + '); use Nano Banana 2 or the local render')
    return True
