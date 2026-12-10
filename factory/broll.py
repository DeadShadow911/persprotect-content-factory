"""Lesson 10B entry point. Local preparation only; no generator transport here."""
from copy import deepcopy
import json
from pathlib import Path
import re

from core import read_json, write_json
from provider_request import digest, file_sha

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
SOURCE = WORKSPACE / 'AI generation/ai-kreativ-challenge/urok-10/attachments/Universal_B-Roll-Director_v2.md'
FIELDS = ('topic', 'objective', 'audience', 'platform', 'model', 'interface', 'mode',
          'architecture', 'script', 'audio', 'entities', 'references', 'must_show',
          'must_avoid', 'tone', 'style_references', 'experiment')
QUESTIONS = {'model': 'Какая модель и интерфейс, или оставить AUTO?',
             'platform': 'Какая площадка, формат и общая длина?',
             'must_avoid': 'Какие ограничения обязательны: лица, текст, речь, предметы?'}


def local(path):
    path = Path(path).resolve()
    if not path.is_relative_to(WORKSPACE):
        raise ValueError('B-roll files must stay inside this workspace')
    return path


def preset():
    return read_json(ROOT / 'presets/broll.json')


def first_response():
    return ('**Скинь контекст'+SOURCE.read_text(encoding='utf-8').split('**Скинь контекст', 1)[1]).strip()


def extract(value):
    if not value:
        return {}
    if isinstance(value, dict):
        return deepcopy(value)
    if not isinstance(value, str):
        raise ValueError('context must be text or a brief object')
    labels = [s.split(':', 1)[0].removeprefix('- ') for s in first_response().splitlines() if s.startswith('- ')]
    found = {}
    for line in value.splitlines():
        text = line.strip().removeprefix('- ')
        for key, label in zip(FIELDS, labels):
            if text.startswith(label + ':'):
                answer = text[len(label)+1:].strip()
                if key=='references' and answer.startswith('изображения / видео / аудио / сториборд:'):
                    answer=answer.split(':',1)[1].strip()
                if answer and answer != '…':
                    found[key] = answer
    return found or {'topic': value.strip()}


def interview(state=None, answer=None, context=None, files=None):
    known = deepcopy((state or {}).get('answers', {}))
    for source in (context, *(files or []), answer if str(answer).strip().upper() not in ('START', 'GO', 'WAIT') else None):
        known.update(extract(source))
    if state is None and answer is None:
        return dict(status='WAIT', answers=known, message=first_response(), questions=[], start_planning=False)
    if isinstance(answer, str) and answer.strip().upper() == 'WAIT':
        return dict(status='WAIT', answers=known, questions=[], start_planning=False)
    if state and state.get('status')=='WAIT' and not answer and not context and not files:
        return deepcopy(state)
    questions = [dict(field=k, question=v) for k, v in QUESTIONS.items() if not known.get(k)][:3]
    return dict(status='BRIEF', answers=known, brief=brief(known), questions=questions, start_planning=True,
                money_consent=False, approvals_invalidated=bool(state and known != state.get('answers')))


def brief(answers):
    a = extract(answers)
    if 'answers' in a:
        a = a['answers']
    p = preset()
    b = {k: deepcopy(a.get(k, p['defaults'].get(k))) for k in FIELDS}
    b.update({k: deepcopy(v) for k, v in a.items() if k not in FIELDS})
    b['assumptions'] = [k for k in FIELDS if k not in a or a[k] in (None, '')]
    for k in FIELDS:
        if b[k] in (None, ''):
            b[k] = deepcopy(p['defaults'][k])
    b['audio'] = {'нет':'OFF','no':'OFF','ambience+foley':'FOLEY ONLY','dialogue':'DIALOGUE+FOLEY','full mix':'ON'}.get(str(b['audio']).strip().casefold(),b['audio'])
    b['architecture'] = {'клипы':'MODULAR SAFE PACK','clips':'MODULAR SAFE PACK','эпизод':'HERO SEQUENCE',
                         'единый эпизод':'HERO SEQUENCE'}.get(str(b['architecture']).strip().casefold(),b['architecture'])
    if str(b['interface']).strip().casefold()=='higgsfield':
        b['interface']='higgsfield'
    b['input_notes'] = deepcopy(a.get('input_notes',{}))
    for key in ('entities','references','style_references'):
        if isinstance(b[key],str):
            if b[key].strip().casefold() not in ('нет','none','no','n/a','—'):
                b['input_notes'][key]=b[key]
            b[key]=[]
    b['purpose'] = a.get('purpose', 'general_broll')
    if b['purpose'] not in ('general_broll', 'wall_text_background'):
        raise ValueError('unknown B-roll purpose')
    b['model'] = p['model_aliases'].get(b['model'], b['model'])
    b['mode'] = {'AUTO': 'I2V', 'first+last frame': 'FL2V', 'references': 'R2V'}.get(b['mode'], b['mode'])
    if b['mode'] not in ('T2V', 'I2V', 'FL2V', 'L2V', 'R2V', 'edit', 'continuation'):
        raise ValueError('unknown generation mode')
    if b['architecture'] not in p['architectures']:
        raise ValueError('architecture must be an explicit B-roll architecture')
    stated_ratio = re.search(r'\b(9:16|16:9|1:1|4:3|3:4|21:9)\b',str(b['platform']))
    b['ratio'] = a.get('ratio') or (stated_ratio[1] if stated_ratio else '9:16' if re.search(r'social|meta|reels|short|tiktok|instagram|соц', str(b['platform']), re.I) else '16:9')
    stated_duration = re.search(r'\b(\d+)\s*(?:seconds|sec|s|сек|с)\b',str(b['platform']),re.I)
    b['edit_duration'] = a.get('edit_duration') or (int(stated_duration[1]) if stated_duration else None)
    if b['edit_duration'] is not None and (type(b['edit_duration']) is not int or not 1 <= b['edit_duration'] <= 600):
        raise ValueError('edit duration must be 1–600 seconds')
    if b['ratio'] not in ('9:16', '16:9', '1:1', '4:3', '3:4', '21:9'):
        raise ValueError('unsupported aspect ratio')
    b['duration'] = a.get('duration', 10 if b['architecture'] == 'HERO SEQUENCE' else 6)
    if type(b['duration']) is not int or not 3 <= b['duration'] <= 15:
        raise ValueError('duration must be 3–15 integer seconds')
    b['product'] = deepcopy(a.get('product', dict(name='PersProtect', type='web_service')))
    if b['product'].get('name') == 'PersProtect' and b['product'].get('type') != 'web_service':
        raise ValueError('PersProtect is a web service; phone is only a prop')
    b['story_status'] = 'synthetic_demonstrator'
    if a.get('story_status', 'synthetic_demonstrator') != 'synthetic_demonstrator':
        raise ValueError('no fabricated customer testimonial or personal experience')
    b['visible_text'] = deepcopy(a.get('visible_text', []))
    b['dialogue'] = deepcopy(a.get('dialogue', []))
    if b['experiment'] not in ('safe', 'balanced', 'bold'):
        raise ValueError('experiment must be safe, balanced or bold')
    if b['purpose'] == 'wall_text_background':
        if b['visible_text'] or b['dialogue'] or ('audio' in a and b['audio'] != 'OFF') or a.get('exact_ui'):
            raise ValueError('wall-text background requires OFF audio and no text, logo, UI or speech')
        b['audio'] = 'OFF'
    if b['audio'] not in p['audio_modes']:
        raise ValueError('choose exactly one audio mode')
    if b['dialogue'] and b['audio'] not in ('DIALOGUE+FOLEY', 'ON', 'SEPARATE PASS'):
        raise ValueError('dialogue conflicts with audio mode')
    from broll_constraints import normalize
    b['constraints'] = normalize(b)
    return b


def route(b):
    model = b['model']
    why = 'Простой независимый кадр с управлением первым изображением.'
    if model == 'AUTO':
        if b.get('audio_timeline') or b['mode'] == 'L2V' or any(d.get('language') == 'Russian' for d in b['dialogue']):
            model, why = 'minimax_h3', 'Нужен формальный звуковой таймлайн или точная привязка кадров; H3 пока только preview.'
        elif b.get('complex_motion') or any(r.get('kind') in ('video', 'audio') for r in b['references'] if isinstance(r, dict)):
            model, why = 'seedance_2_0', 'Смешанные референсы или сложное движение; риск исполнения остаётся.'
        elif b.get('elements') or b.get('multi_shot'):
            model, why = 'kling_o3_image_reference', 'Нужны Elements или отдельные шоты; поля интерфейса ещё требуют проверки.'
        else:
            model = 'kling3_0'
    supported = (model in ('kling3_0', 'seedance_2_0') and b['mode'] in ('T2V', 'I2V', 'FL2V')
                 and not b.get('multi_shot') and b['interface'] == 'higgsfield' and not b.get('input_notes'))
    if model.startswith('kling') and b['ratio'] not in ('9:16', '16:9', '1:1'):
        supported = False
    speech_warning = model.startswith('kling') and any(d.get('language') not in ('English', 'Chinese', 'Japanese', 'Korean', 'Spanish') for d in b['dialogue'])
    if speech_warning:
        supported = False
    if model not in preset()['models']:
        model, supported, why = 'UNIVERSAL', False, 'Интерфейс неизвестен: переносимый английский промпт.'
    return dict(model=model, mode=b['mode'], architecture=b['architecture'], audio=b['audio'], why_ru=why,
                limitation_ru='Точность движения, границ и речи подтверждается только на готовом клипе.' if supported else
                'Только preview: локальная схема не подтверждает режим, метки или язык речи.',
                fallback_ru='Один спокойный I2V-шот; речь отдельно.' if b['mode'] != 'T2V' else 'I2V с одобренным опорным кадром даёт больше контроля.',
                preview_only=not supported, speech_warning=speech_warning)


def command(a):
    try:
        from broll_plan import build, check, report, revise
        from broll_prompts import compile_images, compile_video
        from broll_refs import reference_plan, reference_qa, approve, generation_batch, confirm_bible
        from broll_request import request
        from broll_qa import clip_qa, register_clip
        data = read_json(local(a.file)) if a.file else None
        spec = read_json(local(a.spec)) if a.spec else {}
        action = a.action
        if action == 'interview':
            result = interview(data, a.answer, spec or None)
        elif action == 'brief':
            result = brief(data or spec)
        elif action == 'plan':
            result = build(data or spec)
        elif action == 'check':
            result = check(data)
        elif action == 'revise':
            result = revise(data, a.shot, spec['group'], spec['changes'])
        elif action == 'compile':
            result = dict(images=compile_images(data), videos=[compile_video(data, s['id']) for s in data['shots']])
        elif action == 'reference-plan':
            result = reference_plan(data)
        elif action == 'bible-approve':
            result = confirm_bible(data, spec)
        elif action == 'reference-qa':
            result = reference_qa(data, a.node, a.image, spec)
        elif action == 'reference-approve':
            result = approve(data, a.node, spec)
        elif action == 'reference-batch':
            result = generation_batch(data, a.node, a.out, a.state)
        elif action == 'request':
            if a.file:
                spec['plan_file'] = str(local(a.file))
            result = request(data, a.shot, spec, a.out if a.save else None, a.state)
        elif action == 'clip-qa':
            result = clip_qa(data, spec)
        else:
            result = register_clip(data, spec, a.id, a.by, a.evidence)
        if a.report:
            local(a.report).parent.mkdir(parents=True, exist_ok=True)
            local(a.report).write_text(report(data if action == 'compile' else result), encoding='utf-8')
        if a.save:
            write_json(local(a.save), result)
        if action == 'interview' and result.get('message'):
            print(result['message'])
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 3 if result.get('status') in ('FAIL','HOLD') else 0
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as exc:
        print('B-roll: ' + str(exc))
        return 3


def register(sub, common):
    p = sub.add_parser('broll', help='B-roll director: offline plans, prompts and QA; no generation')
    actions = p.add_subparsers(dest='action', required=True)
    for name in ('interview', 'brief', 'plan', 'check', 'revise', 'compile', 'reference-plan', 'bible-approve',
                 'reference-qa', 'reference-approve', 'reference-batch', 'request', 'clip-qa', 'register'):
        s = actions.add_parser(name, help='B-roll ' + name + '; local preparation only')
        common(s)
        s.set_defaults(fn=command)
        s.add_argument('--file', help='input brief / plan / reference plan / QA JSON')
        s.add_argument('--spec', help='additional JSON: references, observations or exact human decision')
        s.add_argument('--save', help='save result JSON; request also prepares the ordinary VIF batch')
        s.add_argument('--report', help='save human A–L Markdown report (plan/compile)')
        s.add_argument('--answer', help='interview answer; WAIT, START or GO controls planning only')
        s.add_argument('--node', help='reference dependency node ID')
        s.add_argument('--image', help='actual local keyframe PNG')
        s.add_argument('--shot', help='selected shot ID for request')
        s.add_argument('--id', help='new wall-text background registry ID')
        s.add_argument('--by', choices=['max'], help='Max only, after his exact clip SHA decision')
        s.add_argument('--evidence', help='Max words approving this exact clip')
