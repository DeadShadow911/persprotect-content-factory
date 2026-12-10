"""BRIEF-45: lesson 5 (text on a surface) rows for presets/lessons.json. Idempotent; evidence is AST-checked by lesson_evidence.

Statuses follow the critic's reading of the lesson, not the size of the code: a technique whose surfaces wait for Max's
decision, or whose lesson scope the factory covers only in part, stays `partial` with the reason written down.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
LESSON = '../AI generation/ai-kreativ-challenge/urok-5/lesson.md'
META = '../AI generation/ai-kreativ-challenge/urok-5/meta-prompt_text_on_surface.md'
T = 'factory.tests.test_brief45.Brief45.'
SCENARIO = 'surface interview → surface plan → surface review (Max) → gen (ChatGPT по подписке) → textcheck → verdict → export'

PLAN3 = T + 'test_plan_three_surfaces_and_prompt_components'
CAT = T + 'test_catalogue_valid_and_covers_every_lesson_surface'
GATE_ALL = T + 'test_every_usable_surface_passes_the_final_gate'
DIFF = T + 'test_three_clearly_different_surfaces'
MAX = T + 'test_needs_max_decision_surfaces_are_refused_until_decided'
MATERIAL = T + 'test_incompatible_material_refused_with_three_believable_alternatives'
RATIO = T + 'test_ratio_default_recommendation_and_16_9_refused'
CONSTRAINTS = T + 'test_constraints_reach_prompt_and_face_conflict_is_refused'
GATE = T + 'test_final_gate_review_ledger_and_tampering'
HOOKS = T + 'test_hooks_cover_five_techniques_fill_shortages_and_pass_the_plan_gates'
INTERVIEW = T + 'test_interview_eight_steps_memory_vague_answers_and_three_prompts'
DRAFT = T + 'test_draft_idea_requires_human_approval_and_the_same_review'
OVERLAY = T + 'test_overlay_route_plans_a_wave41_static_formats_batch'
MODEL = T + 'test_model_routing_text_on_surface_and_credit_profiles'
NEXT = T + 'test_next_prefers_untried_surfaces_from_different_tiers'
LONG = T + 'test_long_hook_refused_with_shorter_bank_alternatives_nearest_in_meaning'

CATEGORY_ASSERT = ("self.assertEqual(by_id[name]['category'], category)", "by_id[name]['category']")
GATE_ALL_ASSERT = ('self.assertEqual([r for r in results if r[2] is not True], [])', 'results')
REVIEW_ASSERT = ('self.assertTrue(S.verify_batch(saved, self.state))', 'S.verify_batch(saved, self.state)')


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


def row(num, line, title, commands, tests, functions, evidence, default=True, presets=('presets/surfaces.json',), source=LESSON, decision=None, status='implemented'):
    item = dict(id=f'L5.{num}', source=f'{source}:{line}', title_ru=title, status=status,
                implementation=dict(commands=list(commands), presets=list(presets), tests=sorted(set(tests)), functions=list(functions)),
                default_in_mass=default and status == 'implemented', evidence=evidence)
    if item['default_in_mass']:
        item['default_scenario'] = SCENARIO
    if decision:
        item['decision'] = decision
    return item


PLAN_CMD = 'surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --persona woman_55'
REVIEW_CMD = 'surface review --batch out/BATCH --reviewer Max --evidence "Max: прочитал промпты целиком"'
ROWS = [
    row(1, 9, 'Формат «текст на поверхности»: сила в сообщении — коротко, понятно, читаемо (3–10 слов)',
        [PLAN_CMD], [PLAN3], ['surfaces.plan'],
        [ev(PLAN3, 'surfaces.plan', "self.assertEqual([i['copy'] for i in items], [{'hook': self.p['hooks'][0]['text']}] * 3)", 'items',
            'Копия креатива — одна строка банка хуков, без приписок'),
         ev(PLAN3, 'surfaces.plan', "self.assertTrue(3 <= S.word_count(item['hook']) <= 10)", "item['hook']", 'Сообщение 3–10 слов')]),
    row(2, 13, 'Однотонная подложка против интересной текстуры или объекта',
        ['surface list', 'surface plan --hook H001 --surfaces plain_backdrop'], [CAT, GATE_ALL], ['surfaces.validate_catalogue', 'surfaces.catalogue', 'surfaces.plan'],
        [ev(CAT, 'surfaces.validate_catalogue', 'self.assertEqual(errors, [])', 'errors', 'Каталог поверхностей валиден: категории, тиры, материалы, статусы, решения Max, паттерны тона'),
         ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Однотонная подложка и фактурные поверхности каждой категории урока есть в каталоге'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Каждая доступная поверхность, включая однотонную подложку, проходит финальный шлюз (с персоной и без)')]),
    row(3, 16, 'Интерфейсы: заметки, твит/реддит, системное окно, iMessage, push-уведомление',
        [PLAN_CMD, 'surface plan --hook H001 --surfaces notes_app'], [CAT, MAX], ['surfaces.catalogue', 'surfaces.plan'],
        [ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Пять интерфейсов урока — поверхности категории interfaces'),
         ev(MAX, 'surfaces.plan', "self.assertEqual(self.plan3(surfaces=[sid])['items'][0]['surface_id'], sid)", "self.plan3(surfaces=[sid])['items'][0]['surface_id']",
            'Заметки, пост, мессенджер и SMS планируются; системное окно и push ждут решения Max, как их форматы')],
        status='partial', decision='Три из пяти интерфейсов работают (заметки, пост в ленте, диалог/SMS). Системное окно (F05) и push (F41) — needs_max_decision по политике кода (POLICY): fake-UI под правилами Meta решает Max датированной записью в max_decisions; до решения приём не закрыт целиком.'),
    row(4, 18, 'Бытовые вещи: стикер, чек, упаковка, полароид, газета, посадочный, рваный лист',
        [PLAN_CMD], [CAT, GATE_ALL], ['surfaces.catalogue', 'surfaces.surfaces', 'surfaces.plan'],
        [ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Семь бытовых носителей урока — поверхности категории household'),
         ev(CAT, 'surfaces.surfaces', 'self.assertEqual(set(rows), ids)', 'rows', 'Рабочий список поверхностей совпадает с каталогом'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Все доступные бытовые носители проходят план и финальный шлюз')],
        status='partial', decision='Шесть из семи носителей работают; чек (F06) — needs_max_decision по политике кода: прайс-семантика решается Max, как у формата. До решения приём не закрыт целиком.'),
    row(5, 20, 'Город вокруг: билборд, разметка, наклейка на столбе, вывеска, тротуар, транспарант',
        ['surface plan --hook H001 --surfaces neon_sign'], [CAT, DIFF, GATE_ALL], ['surfaces.catalogue', 'surfaces.plan'],
        [ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Шесть городских носителей урока — поверхности категории city'),
         ev(DIFF, 'surfaces.plan', "self.assertEqual([i['surface_id'] for i in sample['items']], ['neon_sign'])", "sample['items']", 'Городская поверхность планируется образцом'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Все городские носители проходят финальный шлюз')]),
    row(6, 22, 'Природа: песок, небо, лёд, дерево, вода',
        ['surface plan --hook H001 --surfaces wood_carving --material paint'], [CAT, MATERIAL, GATE_ALL], ['surfaces.catalogue', 'surfaces.plan'],
        [ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Пять природных поверхностей урока — категория nature'),
         ev(MATERIAL, 'surfaces.plan', "self.assertEqual((surface['material'], surface['letterform'], surface['texture']), ('paint', 'script', 'rough'))", 'surface',
            'Природная поверхность планируется с физически совместимым материалом'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Все пять природных поверхностей проходят финальный шлюз')]),
    row(7, 24, 'Части тела и одежда: татуировка, спина, живот, ладони, лицо, ноги',
        ['surface plan --hook H001 --surfaces palms'], [CAT, MAX], ['surfaces.surfaces', 'surfaces.plan'],
        [ev(CAT, 'surfaces.surfaces', "self.assertTrue(all(r['status'] == 'needs_max_decision' for r in rows.values() if r['people'] == 'face'))", 'rows',
            'Лицо — только по решению Max (правило «текст не на лице»)'),
         ev(MAX, 'surfaces.plan', "self.assertEqual(self.plan3(surfaces=['forearm_tattoo'])['items'][0]['risk_flags'], ['skin_closeup_review'])",
            "self.plan3(surfaces=['forearm_tattoo'])['items'][0]['risk_flags']", 'Кожа крупным планом планируется с риск-флагом; ладони и одежда — без него')],
        status='partial', decision='Ладони, предплечье и одежда работают; спина, живот, ноги, лицо — needs_max_decision по политике кода (POLICY; снятие risk в каталоге не открывает поверхность): до датированной записи решения в max_decisions приём не закрыт целиком.'),
    row(8, 26, 'Необычное: запотевшее зеркало, следы на снегу, отпечаток помады, текст из предметов',
        ['surface plan --hook H001 --surfaces fogged_mirror'], [CAT, DIFF, GATE_ALL], ['surfaces.catalogue', 'surfaces.plan'],
        [ev(CAT, 'surfaces.catalogue', *CATEGORY_ASSERT, 'Четыре необычных носителя урока — категория unusual'),
         ev(DIFF, 'surfaces.plan', "self.assertEqual(mirror['items'][0]['category'], 'unusual')", "mirror['items'][0]['category']", 'Необычная поверхность планируется образцом'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Все необычные носители проходят финальный шлюз')]),
    row(9, 29, 'Почему работает: необычная поверхность заметнее и даёт характер — проверять новые носители',
        ['surface next'], [NEXT], ['surfaces.next_surfaces', 'surfaces.tried'],
        [ev(NEXT, 'surfaces.next_surfaces', "self.assertTrue(all(r['why_ru'] for r in result['recommendations']))", "result['recommendations']", 'Каждая рекомендация объясняет, почему поверхность работает'),
         ev(NEXT, 'surfaces.next_surfaces', "self.assertNotIn(first, [r['value'] for r in again['recommendations']])", "again['recommendations']", 'Опробованная поверхность уступает место новой'),
         ev(NEXT, 'surfaces.tried', 'self.assertEqual(S.tried(self.out, self.state)[first], 1)', 'S.tried(self.out, self.state)[first]', 'Учёт опробованных поверхностей по реестру')]),
    row(10, 37, 'Вариант 1: подложка генерится, текст добавляется поверх в редакторе',
        ['surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --route overlay', 'formats plates --batch out/BATCH', 'formats render --batch out/BATCH'],
        [OVERLAY], ['surfaces.plan'],
        [ev(OVERLAY, 'surfaces.plan', "self.assertEqual(result['mode'], 'static_formats')", "result['mode']",
            'Оверлей сохраняется партией волны 41 (static_formats): её принимают formats plates и formats render'),
         ev(OVERLAY, 'surfaces.plan', "self.assertEqual([i['surface_id'] for i in overlay], ['fridge_sticky', 'notes_app'])", 'overlay',
            'Поверхности с шаблоном планируются снимком волны 41 (плита без текста + локальный текст)'),
         ev(OVERLAY, 'surfaces.plan', "self.assertEqual(snapshot['hook_id'], hook['id'])", "snapshot['hook_id']", 'Выбранный хук сохраняется в снимке оверлея'),
         ev(OVERLAY, 'surfaces.plan', "self.assertEqual(handoffs['wet_sand'][0]['route'], 'generated_only')", "handoffs['wet_sand'][0]['route']",
            'Поверхность без локального шаблона честно отправляется в generated'),
         ev(OVERLAY, 'surfaces.plan', "self.assertEqual([r['target'] for r in mapping['items']], [plated['id']])", "mapping['items']",
            'Конвейер волны 41 строит плиты именно для сохранённой партии оверлея'),
         ev(OVERLAY, 'surfaces.plan', "self.assertEqual(item['copy_lines'], [hook['text']])", "item['copy_lines']",
            'Видимая копия оверлея — только выбранный хук; строки концепта — по явному copy=concept')],
        default=False, decision='Оверлей — реальный снимок волны 41, сохранённый партией static_formats (formats plates → formats render); видимая копия — только выбранный хук (copy=hook, snapshot copy_scope), строки концепта банка — лишь по явному copy=concept; обе линтятся на тон и авторитет, как generated; материал, текстура и ограничения в оверлей не переносятся (not_transferred). Как и предупреждает урок, текст не повторяет фактуру.'),
    row(11, 38, 'Вариант 2: подложка и весь текст одной иллюстрацией',
        [PLAN_CMD, REVIEW_CMD], [GATE, PLAN3, GATE_ALL], ['surfaces.plan', 'surfaces.render', 'surfaces.review_items', 'surfaces.verify_batch'],
        [ev(GATE, 'surfaces.plan', 'self.assertEqual(concepts.conflict_flags(self.p, item), [])', 'item', 'Спланированная позиция проходит собственный аудит шлюза без флагов'),
         ev(PLAN3, 'surfaces.render', "self.assertEqual(rendered, item['prompt'])", 'rendered', 'Промпт позиции — ровно то, что собирает компилятор поверхности'),
         ev(GATE, 'surfaces.review_items', "self.assertEqual(reviewed['reviewed'], [i['id'] for i in batch['items']])", "reviewed['reviewed']",
            'Точные промпты всех трёх позиций читает и утверждает Max (request_review + реестр состояния) до отправки'),
         ev(GATE, 'surfaces.verify_batch', *REVIEW_ASSERT, 'При отправке review на позиции должен совпасть с записью реестра состояния'),
         ev(GATE_ALL, 'surfaces.plan', *GATE_ALL_ASSERT, 'Каждая доступная поверхность проходит шлюз, а не только выбранная тройка')],
        decision='Компилятор не ручается за прозу поверхностей (provenance=False для всех surface-позиций): перед gen Max читает точные промпты (surface review), запись идёт на позиции и в реестр state/prompt-reviews.json; подделка согласия агентом-нарушителем криптографически не предотвращается — как и для всех согласований завода; защита — unattended-режим и человек в сессии.'),
    row(12, 42, 'Быстрый промпт из готовой идеи без мегапромпта',
        ['surface draft --file idea.json', 'surface approve kitchen_window --reviewer Max --reason "Max: окно подходит, лица нет"', 'surface plan --hook H001 --surfaces kitchen_window', REVIEW_CMD],
        [DRAFT], ['surfaces.draft', 'surfaces.approve', 'surfaces.plan', 'surfaces.review_items', 'surfaces.verify_batch'],
        [ev(DRAFT, 'surfaces.draft', "self.assertEqual((row['status'], row['tier'], row['default_material']), ('draft', 'relatable_native', 'finger_trace'))", 'row',
            'Идея человека становится черновиком поверхности с проверками содержания'),
         ev(DRAFT, 'surfaces.approve', "self.assertEqual(approved['status'], 'active')", "approved['status']", 'Только человек активирует черновик'),
         ev(DRAFT, 'surfaces.plan', "self.assertIn('a fogged kitchen window above a sink', item['prompt'])", "item['prompt']", 'Компилятор собирает промпт из идеи, текст только из банка'),
         ev(DRAFT, 'surfaces.review_items', "self.assertEqual(reviewed['reviewed'], [item['id']])", "reviewed['reviewed']", 'Точные промпты на своей поверхности читает и утверждает Max до отправки'),
         ev(DRAFT, 'surfaces.verify_batch', *REVIEW_ASSERT, 'При отправке черновик сверяется с активной одобренной строкой реестра и записью review')],
        default=False, decision='Промпт собирает компилятор завода, не ChatGPT: идея — визуальный сеттинг (только описание, без диктовки текста, капса, брендов, профессий, тела/лица и интерфейсов), рекламный текст из банка; перед gen Max утверждает точные промпты (request_review), при отправке черновик сверяется с реестром.'),
    row(13, 12, 'Мегапромпт: интервью из 8 шагов — один вопрос за раз, 3–6 примеров, память ранних ответов, расплывчатый ответ → 3 варианта',
        ['surface interview --file answers.json'], [INTERVIEW], ['surfaces.interview'],
        [ev(INTERVIEW, 'surfaces.interview', "self.assertEqual((first['step'], first['of'], first['key'], first['done']), (1, 8, 'product', False))", 'first', 'Первый вопрос из восьми'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(ahead['remembered'], ['product', 'mood'])", "ahead['remembered']", 'Ответы наперёд запоминаются и не переспрашиваются'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual((vague['key'], len(vague['clarify'])), ('message', 3))", 'vague', 'Расплывчатый ответ → три конкретных варианта'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(len({c['value'] for c in twice['clarify']}), 3)", "twice['clarify']", 'Поверхность дважды → три разных варианта'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(applied['key'], 'ratio', option)", "applied['key']", 'Каждый предложенный вариант применим как есть и ведёт к следующему шагу'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertTrue(3 <= len(shown['examples']) <= 6)", "shown['examples']", 'На каждом шаге 3–6 примеров для любого угла'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(len(done['prompts']), 3)", "done['prompts']", 'После восьми шагов — ровно три промпта')],
        source=META, status='partial',
        decision='Шаги, память, 3–6 примеров (меньше — честно, с полем shortage и причиной в rule) и уточнения работают; примеры хуков и возражений адаптируются к углу и досье персоны, но рекомендации поверхностей (шаг 4) одинаковы для любого продукта и аудитории — данных о пригодности поверхностей по углам/персонам у завода нет (появятся из результатов рекламы через learn); surface next учитывает только опробованность по реестру.'),
    row(14, 24, 'Маркетинговая психология: Pain→Dream→Bridge, Curiosity Gap, идентичность, Value Framing, слом шаблона, конкретность, loss aversion без стыда',
        ['surface hooks --angle spam_calls --persona woman_55'], [HOOKS, GATE], ['surfaces.hooks', 'surfaces.tone_findings', 'surfaces.plan'],
        [ev(HOOKS, 'surfaces.hooks', "self.assertEqual([h['technique'] for h in result['five']], ['curiosity_gap', 'pain_dream', 'value_framing', 'identity_trigger', 'pattern_disruption'])",
            "result['five']", 'Пять хуков банка — по одному на технику'),
         ev(GATE, 'surfaces.plan', "self.assertEqual(concepts.conflict_flags(self.p, item), ['surface_contract'])", 'item',
            'Сломанные паттерны тона закрывают завод: план отказывает, шлюз флагует позицию'),
         ev(HOOKS, 'surfaces.hooks', "self.assertTrue(all(S.plannable(self.p, S.resolve_hook(self.p, h['id'])) for h in thin['five']))", "thin['five']",
            'Каждая рекомендованная строка проходит те же ворота, что и финальный план'),
         ev(HOOKS, 'surfaces.tone_findings', "self.assertEqual([f['rule'] for f in findings], ['shame_manipulation'])", 'findings', 'Стыдящий текст блокируется')],
        source=META, status='partial',
        decision='Техники — классификация строк банка по пяти типам и запрет стыда/манипуляции/мата (паттерны тона — в каталоге, их исправность проверяет валидатор); «мост» (обещание продукта), конкретность и уместность loss aversion завод не оценивает — компилятор детерминирован, а новые тексты не сочиняются.'),
    row(15, 36, 'Шаги 1–2: продукт (выгода, отличие, реалистичное обещание) и аудитория (боль, желаемое, идентичность, возражение)',
        ['surface interview --file answers.json'], [INTERVIEW], ['surfaces.interview', 'surfaces.objection_for', 'surfaces.doubts'],
        [ev(INTERVIEW, 'surfaces.interview', "self.assertTrue(all(e['benefit'] and e['promise'] and e['differentiator'] for e in first['examples']))", "first['examples']",
            'Шаг 1 — углы досье с выгодой, обещанием и отличием'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertTrue(all(e['pain'] and e['identity'] and e['objection'] and e['reframe'] for e in ahead['examples']))", "ahead['examples']",
            'Шаг 2 — персоны с болью, идентичностью, возражением покупателя и ответом на него'),
         ev(INTERVIEW, 'surfaces.doubts', "self.assertIn(doubt['objection'], [d['doubt'] for d in S.doubts()])", 'S.doubts()',
            'Возражение — исследованное сомнение покупателя из §8 досье (цитата), не переименованный хук'),
         ev(INTERVIEW, 'surfaces.objection_for', "self.assertIn(doubt['objection'], [e['objection'] for e in ahead['examples']])", "doubt['objection']",
            'Шаг 2 показывает это возражение с его ответом (ACKNOWLEDGE → REFRAME → NEW PERSPECTIVE) как контекст, не как текст рекламы'),
         ev(INTERVIEW, 'surfaces.objection_for', "self.assertEqual(len({d['doubt_id'] for d in routed.values()}), len(routed))", 'routed',
            'У каждого угла своё возражение по таблице маршрутов каталога (doubt_routes)')],
        source=META, decision='Возражения — цитаты §8 досье с готовой A→R→NP-строкой; маршрут по углу — слова из presets/surfaces.json → doubt_routes (таблица, не текст); статус строк context_only_not_approved_copy: на креатив они не попадают.'),
    row(16, 98, 'Шаг 3: точное сообщение 3–10 слов, длинный хук → три короче, ближайшие по смыслу, написание фиксируется',
        [PLAN_CMD, 'surface interview --file answers.json'], [LONG, INTERVIEW, PLAN3], ['surfaces.shorter', 'surfaces.interview', 'surfaces.plan'],
        [ev(LONG, 'surfaces.shorter', "self.assertEqual([h['id'] for h in shorter], offered)", 'shorter', 'Отказ по длине перечисляет до трёх коротких строк банка, проходящих ворота плана'),
         ev(LONG, 'surfaces.shorter', 'self.assertEqual(overlaps, sorted(overlaps, reverse=True))', 'overlaps', 'Замены ранжированы по общим значимым словам с исходным хуком'),
         ev(INTERVIEW, 'surfaces.interview',
            "self.assertEqual([h['value'] for h in too_long['clarify']][:len(S.shorter(self.p, S.resolve_hook(self.p, LONG_HOOK)))], [h['id'] for h in S.shorter(self.p, S.resolve_hook(self.p, LONG_HOOK))])",
            "too_long['clarify']", 'Интервью предлагает короткие альтернативы вместо переписывания'),
         ev(PLAN3, 'surfaces.plan', "self.assertEqual(prompt.count('\"' + item['hook'] + '\"'), 1)", 'prompt', 'Точное написание хука один раз в кавычках')],
        source=META, status='partial',
        decision='Длина, фиксация написания и отказ с альтернативами работают; «сохранить смысл» приближено пересечением значимых слов (≥2 общих слов или та же техника с ≥1) между строками банка — смысл как таковой детерминированный завод не оценивает и текст не переписывает; при нехватке близких строк честно сообщается.'),
    row(17, 133, 'Шаг 4: ровно три заметно разные поверхности, правдоподобные для сообщения и аудитории',
        [PLAN_CMD], [PLAN3, DIFF], ['surfaces.plan'],
        [ev(PLAN3, 'surfaces.plan', "self.assertEqual(len({i['category'] for i in items}), 3)", 'items', 'Три позиции — три разные поверхности из трёх категорий'),
         ev(DIFF, 'surfaces.plan', "self.assertEqual(len(same_category['items']), 3)", "same_category['items']", 'Две поверхности одной категории — выбор человека: план собирается'),
         ev(DIFF, 'surfaces.plan', "self.assertTrue(any('share one category' in n for n in same_category['surface_plan']['notes']))", "same_category['surface_plan']['notes']",
            '…с заметкой «урок просит три заметно разных выбора», не отказом'),
         ev(DIFF, 'surfaces.plan', "self.assertEqual([i['surface_id'] for i in sample['items']], ['neon_sign'])", "sample['items']",
            'Один образец допустим; две поверхности или одна и та же дважды — отказ')],
        source=META, decision='«Заметно разные» — суждение человека: завод требует три разные поверхности (одна дважды — отказ), а совпадение категории или тира отмечает заметкой в surface_plan.notes; запрета по категориям в уроке нет (meta-prompt:133).'),
    row(18, 135, 'Шаг 5: визуальный стиль и настроение (UGC, editorial, тёплый свет, контраст, плёнка, сырой смартфон)',
        ['surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --mood warm_morning'], [PLAN3, INTERVIEW], ['surfaces.plan', 'surfaces.interview'],
        [ev(PLAN3, 'surfaces.plan', "self.assertIn(cat['moods'][surface['mood']]['prompt'][1:], prompt)", 'prompt', 'Настроение доходит до промпта вместе со стилем завода'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual([e['value'] for e in mood_step['examples']], list(S.catalogue()['moods']))", "mood_step['examples']", 'Шаг 5 предлагает шесть настроений урока')],
        source=META),
    row(19, 173, 'Шаг 6: исполнение текста — начертание, материал, текстура; физическая совместимость; три альтернативы',
        ['surface plan --hook H001 --surfaces wood_carving --material paint --letterform script --texture rough'], [MATERIAL, INTERVIEW], ['surfaces.alternatives', 'surfaces.plan', 'surfaces.interview'],
        [ev(MATERIAL, 'surfaces.alternatives', "self.assertEqual([a['material'] for a in alternatives], ['carved', 'paint', 'marker'])", 'alternatives',
            'Несовместимый материал → три совместимые замены'),
         ev(MATERIAL, 'surfaces.alternatives', 'self.assertEqual(len(neon), 3)', 'neon', 'Три альтернативы и для поверхности с одним материалом: соседние поверхности, где материал уместен'),
         ev(MATERIAL, 'surfaces.plan', "self.assertEqual([i['effective_snapshot']['surface']['material'] for i in per_surface['items']], ['pen', 'digital', 'carved'])",
            "per_surface['items']", 'Материал задаётся на все три или на каждую поверхность'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual((chalk['key'], len(chalk['clarify'])), ('material', 3))", 'chalk', 'Невозможный материал в интервью → три применимых варианта'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(applied['key'], 'ratio', option)", "applied['key']",
            'Каждый вариант — словарь материалов по поверхностям (или смена поверхности), применяется как есть и завершает шаг'),
         ev(INTERVIEW, 'surfaces.interview', "self.assertEqual(len(set(answers['surfaces'])), 3, option)", "answers['surfaces']",
            'Замена поверхности никогда не дублирует уже выбранную')],
        source=META),
    row(20, 188, 'Шаг 7: пропорции с рекомендацией (4:5 лента, 9:16 вертикаль, 1:1); 16:9',
        ['surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --ratio 9:16'], [RATIO], ['surfaces.plan', 'surfaces.options_for', 'surfaces.validate_catalogue'],
        [ev(RATIO, 'surfaces.plan', "self.assertEqual({i['ratio'] for i in batch['items']}, {'4:5'})", "batch['items']", 'По умолчанию 4:5 для ленты'),
         ev(RATIO, 'surfaces.options_for', "self.assertEqual([o['value'] for o in options if o.get('recommended')], ['4:5'])", 'options', 'Рекомендация шага 7'),
         ev(RATIO, 'surfaces.validate_catalogue', "self.assertTrue(any('static inventory' in e for e in S.validate_catalogue(forged)))", 'S.validate_catalogue(forged)',
            'Инвентарь пропорций — код (RATIOS), правкой каталога 16:9 не открывается')],
        source=META, status='partial', decision='1:1, 4:5, 9:16 с рекомендацией 4:5 работают; 16:9 (YouTube/display) не входит в инвентарь статики Meta — план отказывает с причиной, добавление — решение Max (decisions.md).'),
    row(21, 204, 'Шаг 8: ограничения кампании (без лица, спокойно, чистая зона, тёплые цвета, без стокового глянца; не выдумывать claims)',
        ['surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --constraint no_face --constraint clear_zone_top_right', 'surface freeze --check'], [CONSTRAINTS, GATE, CAT], ['surfaces.plan', 'surfaces.validate_catalogue', 'surfaces.freeze_table'],
        [ev(CONSTRAINTS, 'surfaces.plan', 'self.assertIn(part, prompt)', 'prompt', 'Каждое ограничение доходит до промпта'),
         ev(CONSTRAINTS, 'surfaces.plan', "self.assertEqual(banner['items'][0]['surface_id'], 'protest_banner')", "banner['items'][0]['surface_id']",
            'Ограничение «без лица» совместимо с телом без лица и конфликтует с лицом'),
         ev(GATE, 'surfaces.plan', "self.assertIn('surface_review', concepts.conflict_flags(self.p, forged))", 'forged',
            'Описание сцены не обходит запреты: диктовка текста, бренды, авторитет, тело, лицо и интерфейсы в своей поверхности отклоняются шлюзом даже с подписью review'),
         ev(CAT, 'surfaces.validate_catalogue', "self.assertTrue(any(e.startswith(sid + ':') and 'scene type' in e for e in S.validate_catalogue(relabelled)), sid)", 'S.validate_catalogue(relabelled)',
            'Политика по типу сцены: портрет, бедро, системный диалог или уведомление не проходят через соседний разрешённый id (ладони, предплечье, заметки, мессенджер)'),
         ev(GATE, 'surfaces.freeze_table', "self.assertEqual(S.freeze_table()['drift'], ['fridge_sticky'])", "S.freeze_table()['drift']",
            'Проза сцен каталога заморожена в коде (surfaces_policy.SCENE_SHA256): любая правка JSON — дрейф, который валидатор, план и шлюз отклоняют; синонимы и ложные отрицания не обходят политику')],
        decision='Сцена каталожной поверхности — решение политики, не свободная проза: правка JSON отклоняется, пока таблица surfaces_policy.SCENE_SHA256 не обновлена в проверенной волне с записью решения в docs/decisions.md (surface freeze --print); черновики людей заморожены хешем одобрения.',
        source=META),
    row(22, 206, 'Финальные правила: ровно три промпта, по одному на поверхность; сообщение один раз; без терминов фреймворков; разные, но одна кампания',
        [PLAN_CMD, 'surface interview --file answers.json --prompts-only'], [PLAN3], ['surfaces.plan', 'surfaces.framework_terms'],
        [ev(PLAN3, 'surfaces.plan', "self.assertEqual(len({i['prompt'] for i in items}), 3)", 'items', 'Три заметно разных промпта одной кампании'),
         ev(PLAN3, 'surfaces.framework_terms', 'self.assertEqual(S.framework_terms(cat, prompt), [])', 'S.framework_terms(cat, prompt)', 'Терминов фреймворков в промпте нет'),
         ev(PLAN3, 'surfaces.plan', "self.assertIn('appears once', prompt)", 'prompt', 'Сообщение появляется один раз')],
        source=META),
    row(23, 222, 'Состав промпта: поверхность и сеттинг, текст в кавычках, стиль/материал/взаимодействие, намёки на аудиторию, камера, свет и текстура, фокус, контраст, пропорции, без лишнего текста и AI-лейблов',
        [PLAN_CMD], [PLAN3], ['surfaces.plan', 'surfaces.render'],
        [ev(PLAN3, 'surfaces.plan', 'self.assertIn(part, prompt)', 'prompt', 'Каждый компонент из списка урока присутствует в промпте'),
         ev(PLAN3, 'surfaces.render', "self.assertEqual(rendered, item['prompt'])", 'rendered', 'Промпт собран компилятором по рекомендованному шаблону урока')],
        source=META),
    row(24, 47, 'Генерация: Nanobanana 2 или GPT-Image-2 (или прямо в чате ChatGPT)',
        [PLAN_CMD, 'surface plan --hook H001 --surfaces fridge_sticky,notes_app,wet_sand --model nano_banana_2'], [MODEL], ['surfaces.plan'],
        [ev(MODEL, 'surfaces.plan', "self.assertEqual([i['model'] for i in paid['items']], ['nano_banana_pro'] * 3)", "paid['items']", 'Выбор Nano Banana — модель всех трёх позиций'),
         ev(MODEL, 'surfaces.plan', "self.assertEqual([i['model'] for i in lesson_name['items']], ['nano_banana_pro'] * 3)", "lesson_name['items']",
            'Имя урока nano_banana_2 принимается как тот же маршрут Higgsfield'),
         ev(MODEL, 'surfaces.plan', "self.assertEqual(paid['est_credits'], 3 * self.p['models']['default']['cost_credits'])", "paid['est_credits']",
            'Цена из models.json; согласие на сумму — у gen')],
        presets=('presets/surfaces.json', 'presets/model_routing.json', 'presets/models.json'),
        decision='По умолчанию ChatGPT по подписке (решение Max 05.10); Nano Banana 2 (= nano_banana_pro в Higgsfield) / GPT Image 2 — явный выбор с кредитами.'),
    row(25, 52, 'Примеры со страницы урока как референсы поверхностей',
        ['surface list'], [CAT], ['surfaces.catalogue'],
        [ev(CAT, 'surfaces.catalogue', "self.assertTrue(all(e['surface'] in ids for e in cat['lesson_examples']))", "cat['lesson_examples']",
            'Каждый описанный пример страницы соответствует поверхности каталога')],
        status='partial', decision='Картинки не скачивались (подписанные ссылки Notion инструмент не отдаёт); 6 из ~70 примеров описаны глазами и привязаны к поверхностям; остальные не исследованы.'),
]

CANVAS = 'factory.tests.test_brief45.Canvas45.'
L124_EVIDENCE = [
    ev('factory.tests.test_fix40b.Fix40.test_canvas_schema_config_source_and_verified_price', 'lesson_presets.plan',
       "self.assertEqual(result['est_credits'],96)", "result['est_credits']", 'Котировка по формуле, подтверждённой живым списанием 09.10.2026'),
    ev(CANVAS + 'test_canvas_plan_is_priced_by_the_live_verified_formula', 'lesson_presets.plan',
       "self.assertEqual(result['est_credits'], 6 * 8 * 2)", "result['est_credits']", 'Кадры × fps × цена кадра; unitScale не делитель'),
    ev(CANVAS + 'test_canvas_plan_is_priced_by_the_live_verified_formula', 'lesson_presets.live_facts',
       "self.assertEqual(live['cost']['charged_credits'], 8.0)", "live['cost']['charged_credits']", 'Факты живого прогона: списано ровно 8 кредитов'),
    ev(CANVAS + 'test_submit_requires_exact_amount_registers_attempt_before_transport_and_never_resubmits', 'lesson_presets.submit',
       "self.assertEqual(seen, [('submitting', 'a1', result['request'])])", 'seen', 'Попытка уже записана в журнал, когда транспорт получает точный запрос'),
    ev(CANVAS + 'test_submit_requires_exact_amount_registers_attempt_before_transport_and_never_resubmits', 'lesson_presets.submit',
       "self.assertEqual(sent['merged']['jobs']['0']['job_id'], JOB)", "sent['merged']['jobs']['0']['job_id']", 'Ответ транспорта привязан к попытке'),
    ev(CANVAS + 'test_merge_binds_only_the_plans_own_job', 'lesson_presets.merge_response',
       "self.assertEqual(merged['jobs']['0']['job_id'], JOB)", "merged['jobs']['0']['job_id']",
       'Ответ отправки (job_ids) привязывается только к открытой попытке; ответ jobs_wait описывает только уже привязанный job, чужой UUID отклоняется'),
    ev(CANVAS + 'test_merge_fetch_review_chain_feeds_the_next_pass', 'lesson_presets.fetch_result',
       "self.assertEqual(fetched['media']['0']['sha256'], P.sha(bdir / fetched['media']['0']['path']))", "fetched['media']['0']['sha256']",
       'Результат скачан, проверен probe и SHA совпадает с байтами файла'),
    ev(CANVAS + 'test_merge_fetch_review_chain_feeds_the_next_pass', 'lesson_presets.review_result',
       "self.assertEqual(review['verdict'], 'approve')", "review['verdict']", 'Отдельный человеческий вердикт на байты результата'),
    ev(CANVAS + 'test_merge_fetch_review_chain_feeds_the_next_pass', 'lesson_presets.status',
       "self.assertEqual(status['review']['verdict'], 'approve')", "status['review']['verdict']", 'Статус плана показывает журнал, медиа и вердикт'),
]
L124_COMMANDS = ['style-preset list', 'style-preset plan --file preset.json',
                 'style-preset submit --plan out/PRESET-x --confirm-credits 96 --evidence go',
                 'style-preset merge --plan out/PRESET-x --file response.json --for-attempt a1',
                 'style-preset fetch --plan out/PRESET-x',
                 'style-preset review --plan out/PRESET-x --verdict approve --reviewer Max --evidence ok',
                 'style-preset status --plan out/PRESET-x']
L124_DECISION = ('BRIEF-44b (09.10.2026): транспорт execute_preset проверен живым прогоном по go Max на видеопресете Canvas (списано ровно 8 кр.; '
                 'формула credits = frames × fps × цена кадра подтверждена) и зашит: котировка, submit с точной суммой и журналом попытки до отправки, '
                 'merge только своего job (ответ jobs_wait никогда не привязывает новый job, даже к открытой попытке), fetch с probe/SHA, '
                 'отдельный человеческий вердикт; результат может быть источником следующего прохода. '
                 'Остаётся partial: урок говорит о пресетах стилизации генераторов ИЗОБРАЖЕНИЙ — их схема на Higgsfield не снята '
                 '(uncaptured: image_generator_preset_schema); нужен read-only снимок get_preset_instructions для пресета картинок и план по тому же маршруту.')


def update_l124(data):
    row = next(r for r in data['items'] if r['id'] == 'L1.24')
    stale = ('unverified_price', 'missing_contracts')
    kept = [e for e in row.get('evidence', []) if not any(s in e['test'] for s in stale) and 'test_brief45' not in e['test']]
    row['evidence'] = kept + L124_EVIDENCE
    row['status'] = 'partial'
    row['decision'] = L124_DECISION
    row['implementation']['commands'] = L124_COMMANDS
    row['implementation']['tests'] = sorted({e['test'] for e in row['evidence']}
                                            | {'factory.tests.test_fix40b_r5.FixR5.test_canvas_states_verified_transport_without_promoting_image_lesson',
                                               'factory.tests.test_fix40b.Fix40.test_canvas_rejects_approved_png_and_missing_other_schema',
                                               'factory.tests.test_lessons_statics.Statics.test_profile_controls_and_model_advice_are_free'})
    row['implementation']['functions'] = sorted({e['function'] for e in row['evidence']})
    row['default_in_mass'] = False
    row.pop('review40r5_status', None)
    return row


def main():
    raw = REGISTRY.read_bytes()
    data = json.loads(raw.decode('utf-8-sig'))
    data['items'] = [r for r in data['items'] if not r['id'].startswith('L5.')] + ROWS
    update_l124(data)
    text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    REGISTRY.write_bytes((text.replace('\n', '\r\n') if b'\r\n' in raw else text).encode('utf-8'))
    print(len(ROWS), 'L5 rows written;', len(data['items']), 'items total')


if __name__ == '__main__':
    main()
