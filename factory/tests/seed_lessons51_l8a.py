"""Idempotent, evidence-bound lesson 8A status update. Other rows are untouched."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__=='__main__':sys.path[:0]=[str(ROOT.parent),str(ROOT)]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief51_ugc.Brief51UGC.'

# ID, production function, behavioral assertion, observed result, partial reason.
ROWS = [
    (1, 'ugc_story.interview', "self.assertEqual(state['question']['field'], 'product')", "state['question']['field']", None),
    (2, 'ugc_story.build_story', "self.assertEqual((card['status'], card['automatic_spend']), ('awaiting_references', False))", "(card['status'], card['automatic_spend'])", None),
    (3, 'ugc_story.build_story', "self.assertEqual(card['product']['mode'], 'SCREEN / UI ANCHOR')", "card['product']['mode']", 'Первый экран закреплён снимком/SHA; новый сценарий и допустимые утверждения требуют решения Max.'),
    (4, 'ugc_story.concepts', "self.assertEqual(choices[0]['persona'], 'mom_38')", "choices[0]['persona']", None),
    (5, 'ugc_story.concepts', "self.assertEqual(len({(r['scene'], r['action']) for r in choices}), 3)", "len({(r['scene'], r['action']) for r in choices})", None),
    (6, 'ugc_story.model_contract', "self.assertIn('preview only', models[0]['preview_reason'])", "models[0]['preview_reason']", None),
    (7, 'ugc_story.build_story', "self.assertEqual(''.join(p['text'] for p in card['parts']), brief['speech']['text'])", "''.join(p['text'] for p in card['parts'])", 'Четыре режима и точная речь работают; новый сценарий/подачу утверждает Max, реальная речь модели не проверена.'),
    (8, 'ugc_story.reference_plan', "self.assertEqual(plan['character_mode'], 'QUICK')", "plan['character_mode']", None),
    (9, 'ugc_refs.inspect_manifest', "self.assertEqual([r['role'] for r in inspected['assets']], ['CHARACTER', 'UI'])", "[r['role'] for r in inspected['assets']]", 'Контракт реальных изображений и содержательной QA работает; фактическую инспекцию/создание досок выполняет часть B и человек.'),
    (10, 'ugc_story.build_story', "self.assertEqual(card['recording']['structure'], structure)", "card['recording']['structure']", None),
    (11, 'ugc_prompts.packages', "self.assertEqual(rows[0]['speech'], brief['speech']['text'])", "rows[0]['speech']", 'Инструкции английские, исходная речь не меняется; перевод/адаптация требуют отдельной копии Max, качество языков не проверено.'),
    (12, 'ugc_story.build_story', "self.assertEqual(card['product']['visible_disclosure'], '')", "card['product']['visible_disclosure']", 'Ложные отзывы и опыт блокируются, происхождение внутреннее; смысл нового сценария требует review Max.'),
    (13, 'provider_request.validate', "self.assertEqual(len(result), 64)", "len(result)", None),
    (14, 'ugc_timing.split_exact', "self.assertEqual(''.join(parts), text)", "''.join(parts)", None),
    (15, 'ugc_timing.kling_duration', "self.assertEqual(durations, [3, 4, 10])", 'durations', None),
    (16, 'ugc_timing.seedance_duration', "self.assertEqual([t['duration'] for t in timings], [15, 13, 12])", "[t['duration'] for t in timings]", None),
    (17, 'ugc_prompts.packages', "self.assertEqual([r['speech'] for r in kling], [r['speech'] for r in seedance])", "[r['speech'] for r in kling]", None),
    (18, 'ugc_prompts.packages', "self.assertIn('Visible lips remain naturally closed', rows[-1]['prompt'])", "rows[-1]['prompt']", 'Режимы разделены по предложениям, VO требует закрытых губ в промпте и SHA-QA; реальный lip-sync ещё не проверен.'),
    (29, 'ugc_refs.resolve_controls', "self.assertEqual(resolved['hero:face']['value'], 'A')", "resolved['hero:face']['value']", None),
    (30, 'ugc_refs.select', "self.assertEqual([a['asset'] for a in selected['direct']], ['hero', 'ui'])", "[a['asset'] for a in selected['direct']]", None),
    (31, 'ugc_refs.select', "self.assertEqual(refs['first_frame']['status'], 'OMITTED')", "refs['first_frame']['status']", None),
    (37, 'ugc_refs.select', "self.assertEqual(selected['manifest_sha256'], sha(self.manifest))", "selected['manifest_sha256']", 'Файлы, QA, решения и отзыв допуска перепроверяются по SHA; конкретные герои/UI и права ждут человеческих решений части B.'),
    (38, 'ugc_prompts.packages', "self.assertEqual(list(rows[0]['request']['media']), ['start_image'])", "list(rows[0]['request']['media'])", 'HF standard I2V, Omni refs и Seedance 2.0 по локальным снимкам; неизвестная поверхность и Custom — preview-only, контракт prompt/multi_prompt не установлен.'),
    (39, 'ugc_prompts.check_length', "self.assertEqual(P.check_length('x'*2000, 'seedance_2_0'), 2000)", "P.check_length('x'*2000, 'seedance_2_0')", None),
    (40, 'ugc_prompts.custom_multishot', "self.assertEqual(custom['duration'], sum(s['duration'] for s in custom['multi_prompt']))", "custom['duration']", 'Речевые окна, мотивированные шоты и ограничения Custom проверяются локально; фактические склейки генератора требуют просмотра, Custom только предпросмотр.'),
    (41, 'ugc_assemble.assemble', "self.assertEqual(result['duration'], sum(durations.values()))", "result['duration']", 'Рабочая сборка через vif_edit с проверкой порядка, длительности и звука; настоящий ffmpeg-прогон пропущен в песочнице, выполнит Claude.'),
    (42, 'ugc_prompts.packages', "self.assertEqual(rows[1]['speech'], '')", "rows[1]['speech']", 'Отдельные немые генерации и SHA-QA предусмотрены; реальные губы/фон/постоянство героя требуют генерации и просмотра.'),
    (43, 'ugc_story.package', "self.assertEqual(row['prompt'], batch['items'][0]['prompt'])", "row['prompt']", None),
]


def mark(data):
    import ast
    source = ROOT / 'tests/test_brief51_ugc.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Brief51UGC')
    tests = {int(n.name.split('_')[2]): n.name for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_l8_')}
    by = {r['id']: r for r in data['items']}
    for number, function, assertion, observes, reason in ROWS:
        row = by[f'L8.{number}']
        test = T + tests[number]
        row.update(status='partial' if reason else 'implemented', default_in_mass=False,
                   implementation=dict(commands=['vif.py ugc-story plan --brief brief.json'], presets=['presets/ugc_story.json'],
                                       tests=[test], functions=[function]),
                   evidence=[dict(test=test, function=function, assertion=assertion, observes=observes, requirement=row['title_ru'])])
        if reason:
            row['decision'] = reason
        else:
            row.pop('decision', None)
    return data


def main():
    data = mark(json.loads(REGISTRY.read_text(encoding='utf-8')))
    from lesson_evidence import check
    errors = {r['id']: check(r) for r in data['items'] if r['id'] in {f'L8.{n}' for n, *_ in ROWS}}
    errors = {k:v for k,v in errors.items() if v}
    if errors:
        raise ValueError(errors)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1)+'\n', encoding='utf-8')
    print(f'updated {len(ROWS)} lesson 8A rows; other statuses unchanged')


if __name__ == '__main__':
    main()
