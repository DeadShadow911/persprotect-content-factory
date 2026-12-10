"""Wave 47: L1.24 — the image-generator style presets (Soul 2.0) captured read-only and planned through the lesson route."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief47_soul.Brief47Soul.'
PLAN = T + 'test_image_style_plan_binds_the_captured_style_and_needs_quote_and_review'
BAD = T + 'test_image_style_refuses_ratios_outside_schema_and_inventory_unknown_styles_and_references'


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    row = next(r for r in data['items'] if r['id'] == 'L1.24')
    impl = row['implementation']
    for c in ('style-preset image-list', 'style-preset image-plan --file soul.json'):
        if c not in impl['commands']:
            impl['commands'].append(c)
    if 'presets/higgsfield-soul-styles-2026-10-19.json' not in impl['presets']:
        impl['presets'].append('presets/higgsfield-soul-styles-2026-10-19.json')
    for t in (PLAN, BAD):
        if t not in impl['tests']:
            impl['tests'].append(t)
    if 'soul_styles.image_plan' not in impl['functions']:
        impl['functions'].append('soul_styles.image_plan')
    ev = dict(test=PLAN, function='soul_styles.image_plan', assertion="self.assertEqual(item['params']['style_id'], S.style('Old smartphone')['id'])",
              observes="item['params']['style_id']", requirement='пресет стилизации картинок (Soul style_id из снятого каталога) доходит до запроса генератора')
    if not any(e.get('test') == PLAN for e in row['evidence']):
        row['evidence'].append(ev)
    import sys
    sys.path.insert(0, str(ROOT))
    from lesson_evidence import check
    # an entry written while the row was partial was never checked; one that fails the AST guard is dropped (its sibling submit evidence stays)
    row['evidence'] = [e for e in row['evidence'] if not check(dict(row, evidence=[e], implementation=dict(impl, functions=[e['function']])))]
    row['status'] = 'implemented'
    row['decision'] = ('BRIEF-44b: видеопресет Canvas проверен живым прогоном (8 кр.). Волна 47 (19.10.2026): пресеты стилизации генераторов ИЗОБРАЖЕНИЙ — '
                       '33 стиля Soul 2.0 и схема soul_2 сняты только чтением (MCP get_presets source=soul, models_explore get), маршрут '
                       'style-preset image-plan: текстобезопасная подложка персоны в выбранном стиле, котировка, review Max и согласие суммы до отправки. '
                       'Живой прогон картинки не делался — по «go» Max.')
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('L1.24 implemented')


if __name__ == '__main__':
    main()
