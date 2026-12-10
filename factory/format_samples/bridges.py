# -*- coding: utf-8 -*-
"""Призыв объясняет, почему от этой боли идти на проверку почты. Главная находка проверки смысла: 179 из 300 текстов не связывали боль с проверкой.
Варианты разные внутри направления, образец берёт свой по номеру. Основание — bridges в presets/product_truth.json."""
DIRS = ['SP', 'SC', 'LK', 'DB', 'FS', 'ID']
ORDER = ['cat', 'billo', 'ollie', 'bb', 'hollow', 'manual', 'fyxer', 'ourplace', 'patel', 'butcher', 'hoot', 'rocket', 'superside', 'seed', 'fiverr2', 'prose', 'calm', 'bark', 'mammoth', 'noom', 'headspace', 'hers', 'pixel', 'primal', 'armra2', 'mind', 'ag1list', 'ag1week', 'ryze', 'upwork', 'vista', 'clickup', 'qure', 'hum', 'burga', 'hawke', 'sans', 'byredo', 'liven', 'onnit', 'flow', 'grove', 'rheal', 'loop', 'stone', 'atlas', 'orgain', 'bonobos', 'motion', 'function']
LONG = dict(
 SP=['We ask the sellers to take it down. Start with a free email check', 'Blocking can’t keep up. We go after the lists. Start with a free email check', 'Spam calls are how scams find you. Start with a free email check', 'We ask the sellers to take it down. First step: free email check'],
 SC=['They often start with leaked details. Check your email free', 'See what scammers may already have. Free email check', 'It’s not your fault. See what leaked with a free email check', 'Know what leaked before they call. Free email check'],
 LK=['See which breaches your email is in. Free with PersProtect', 'Find out what leaked. Free email check with PersProtect', 'Is your email in a known breach? Check free with PersProtect', 'See what leaked and when. Free email check'],
 DB=['We ask them to take it down. Start with a free email check', 'We file the forms for you. Start with a free email check', 'We do the paperwork. You start with a free email check', 'We ask them to take it down. First step: free email check'],
 FS=['Stolen logins end up in leaks. Check your email free', 'Did a fake page get your login? Free email check', 'Fake pages steal logins. See if your email leaked, free', 'See if your email is in a known breach. Free with PersProtect'],
 ID=['It can start with a leak. Check your email free', 'See what leaked before it’s used. Free email check', 'Look early. See what leaked for your email, free', 'Leaked details can open doors. Free email check with PersProtect'],
)
SHORT = dict(
 SP=['WE GO AFTER THE LISTS. START WITH A FREE EMAIL CHECK', 'WE ASK FOR TAKEDOWNS. FIRST STEP: FREE EMAIL CHECK'],
 SC=['SEE WHAT LEAKED: FREE EMAIL CHECK', 'SEE WHAT MAY HAVE LEAKED: FREE EMAIL CHECK'],
 LK=['SEE WHAT LEAKED: FREE EMAIL CHECK', 'FIND YOUR BREACHES: FREE EMAIL CHECK'],
 DB=['WE FILE THE FORMS. FIRST STEP: FREE EMAIL CHECK', 'WE ASK THEM TO TAKE IT DOWN. START WITH A FREE EMAIL CHECK'],
 FS=['DID YOUR LOGIN LEAK? FREE EMAIL CHECK', 'SEE WHAT LEAKED: FREE EMAIL CHECK'],
 ID=['SEE WHAT LEAKED: FREE EMAIL CHECK', 'LOOK EARLY: FREE EMAIL CHECK'],
)


def cta(key, d):
    return LONG[d][ORDER.index(key) % len(LONG[d])]


def short(key, d):
    return SHORT[d][ORDER.index(key) % len(SHORT[d])]


def apply(M, key):
    """Подставляет призывы образца в модуль сборки: функции читают CTAS и SHORT по номеру направления."""
    M.CTAS = [cta(key, d) for d in DIRS]
    M.SHORT = [short(key, d) for d in DIRS]
