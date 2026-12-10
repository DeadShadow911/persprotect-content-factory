"""Deterministic visual planning and preflight; visual truth still needs a human."""
from copy import deepcopy
from itertools import combinations
import math
import re

from broll import brief, route, preset, QUESTIONS
from provider_request import digest
import broll_constraints as constraints

JOBS = ('hook', 'establish', 'proof', 'feature', 'process', 'human reaction', 'transition', 'pattern interrupt', 'payoff', 'CTA background')


def risk(subject, action, camera, flags=None, reduction=None):
    scores = (subject, action, camera)
    if any(type(v) is not int or not 0 <= v <= 3 for v in scores):
        raise ValueError('three complexity scales must be integers 0–3')
    flags = flags or {}
    if set(flags) - set(preset()['risk_flags']) or any(type(v) is not bool for v in flags.values()):
        raise ValueError('exactly six possible boolean risk conditions')
    raw = sum(scores) + sum(flags.values())
    label = 'LOW' if raw <= 3 else 'MEDIUM' if raw <= 6 else 'HIGH'
    adjusted = label
    if reduction:
        if (set(reduction) != {'bands', 'feature', 'schema_evidence'} or reduction['bands'] != 1 or
                not reduction['feature'] or not reduction['schema_evidence']):
            raise ValueError('risk reduction needs confirmed feature evidence and at most one band')
        from broll_request import capability
        evidence = reduction['schema_evidence']
        if not isinstance(evidence,dict) or evidence.get('model') not in ('kling3_0','seedance_2_0'):
            raise ValueError('risk reduction needs a verified local capability snapshot')
        captured = capability(evidence['model'])
        if evidence.get('sha256') != captured['sha256'] or reduction['feature'] not in {p['name'] for p in captured['schema']['params']}:
            raise ValueError('risk reduction feature is not confirmed by the current schema')
        adjusted = {'HIGH': 'MEDIUM', 'MEDIUM': 'LOW', 'LOW': 'LOW'}[label]
    return dict(raw=raw, label=label, adjusted=adjusted, scores=list(scores), flags=flags, reduction=reduction)


def capacity(duration, beats=1, shots=1, reaction=False):
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 3 <= duration <= 15:
        raise ValueError('visual duration outside 3–15 seconds')
    limits = (1, 1) if duration <= 8 else (2, 3) if duration <= 12 else (3, 5)
    if any(type(x) is not int or x < 1 for x in (beats, shots)) or beats > limits[0] or shots > limits[1] or reaction and duration < 6:
        raise ValueError('split overloaded action into independent clips; never accelerate it')
    return dict(max_beats=limits[0], max_shots=limits[1], reaction=duration >= 6)


def split_actions(actions, duration=6):
    if not actions or any(not a.strip() for a in actions):
        raise ValueError('explicit physical actions required')
    capacity(duration)
    return [dict(action=a, duration=duration, instruction_ru='Самостоятельная вставка с устойчивым входом и выходом.') for a in actions]


def camera(moves, reason=None):
    known = preset()['cameras']
    if not moves or any(m not in known for m in moves) or len(set(moves)) != len(moves):
        raise ValueError('unknown or duplicate camera behavior')
    if len(moves) > 1 and (not reason or 'static' in moves or len(moves) > 2 or set(moves) != {'truck', 'pan'}):
        raise ValueError('one camera behavior; only a justified mechanically coupled truck/pan exception')
    return '; '.join(known[m] for m in moves)


def valid_mix(shots):
    n = len(shots)
    counts = {k: sum(s['risk']['label'] == k for s in shots) for k in ('LOW', 'MEDIUM', 'HIGH')}
    if n == 8:
        ok = counts['LOW'] >= 5 and counts['MEDIUM'] <= 2 and counts['HIGH'] <= 1
    elif 10 <= n <= 12:
        ok = .60 <= counts['LOW']/n <= .75 and .20 <= counts['MEDIUM']/n <= .35 and counts['HIGH'] <= 1
    else:
        ok = 6 <= n <= 12 and counts['LOW'] >= math.ceil(n*.60) and counts['HIGH'] <= 1
    return ok and sum(counts.values()) == n


def diversity(shots, full=True):
    issues = []
    if len({s['id'] for s in shots}) != len(shots):
        issues.append('duplicate_shots')
    if len({s['action'] for s in shots}) != len(shots):
        issues.append('duplicate_actions')
    if sum(s['face_free'] for s in shots) < 2:
        issues.append('two_face_free')
    if full:
        if set(s['scale'] for s in shots) != {'wide', 'medium', 'close', 'macro'}:
            issues.append('shot_scales')
        tags = set(t for s in shots for t in s['tags'])
        if not {'environment', 'human_evidence', 'premium', 'UGC', 'transition'} <= tags:
            issues.append('idea_coverage')
        if sum('metaphor' in s['tags'] for s in shots) < 2:
            issues.append('two_metaphors')
        if not any('pattern_interrupt' in s['tags'] and s['risk']['label'] != 'HIGH' for s in shots):
            issues.append('safe_pattern_interrupt')
        if not {'hook', 'proof', 'feature', 'process', 'human reaction', 'payoff'} <= {s['job'] for s in shots}:
            issues.append('story_functions')
    return issues


def select(ideas, count=8):
    if type(count) is not int or not 6 <= count <= 12:
        raise ValueError('final modular shot count must be 6–12')
    for choice in combinations(ideas, count):
        if valid_mix(choice) and not diversity(choice, full=count >= 8):
            return deepcopy(list(choice))
    raise ValueError('impossible risk/diversity mix; add useful distinct ideas, not duplicated filler')


def bible(shots, b):
    visual = deepcopy(preset()['visual'])
    if b['tone'] not in ('premium', 'UGC', 'documentary', 'stylized', 'mix'):
        raise ValueError('choose a supported dominant visual tone')
    if b['tone'] != 'mix':
        visual['style'] = {'premium': 'photoreal controlled studio lighting', 'UGC': 'photoreal available-light phone capture',
                           'documentary': 'photoreal observational documentary', 'stylized': 'restrained tactile illustration'}[b['tone']]
    if b.get('visual'):
        if set(b['visual']) - set(visual):
            raise ValueError('unknown visual lock')
        visual.update(b['visual'])
    if len(visual['textures']) > 2 or not visual['style']:
        raise ValueError('one visual language, at most two supporting textures')
    ids = [s['id'] for s in shots]
    defaults = [('CHAR-01', 'one synthetic demonstrator, face outside frame unless specified', 'face and body proportions'),
                ('PRODUCT-01', 'PersProtect is a web service; the phone is a prop, not the product', 'web service nature'),
                ('PROP-01', 'one unbranded matte dark phone with an unreadable screen', 'shape and finish'),
                ('LOCATION-01', 'a quiet desk below a plain warm neutral wall', 'window on the left and wall geometry'),
                ('WARDROBE-01', 'a plain soft grey long sleeve with natural folds', 'colour and fabric')]
    def relevant(ident, shot):
        if ident.startswith(('CHAR','WARDROBE')):
            return shot['scores'][0] > 0
        if ident.startswith('PROP'):
            return 'phone' in shot['initial']+' '+shot['action']
        return True
    entities = b['entities'] or [dict(id=i, descriptor=d, anchors=[a], allowed=['shot scale'], forbidden=['identity or material drift'],
                                       source='planned synthetic anchor', shots=[s['id'] for s in shots if relevant(i,s)]) for i, d, a in defaults]
    if len({e['id'] for e in entities}) != len(entities):
        raise ValueError('duplicate entity ID')
    for e in entities:
        if not re.fullmatch(r'(CHAR|PRODUCT|PROP|LOCATION|WARDROBE)-\d{2}', e['id']) or any(not e.get(k) for k in ('descriptor', 'anchors', 'allowed', 'forbidden', 'source', 'shots')):
            raise ValueError('incomplete continuity entity')
        if set(e['shots']) - set(ids):
            raise ValueError('entity refers to a missing shot')
    return dict(entities=entities, visual=visual, direction=dict(entry='left', gaze='right', travel='right', hand='right',
                  product_orientation='N/A: web service', match_vector='right'), style_references=b['style_references'])


def audio_spec(b, duration):
    speakers = {}
    for line in b['dialogue']:
        required = ('speaker', 'text', 'language', 'accent', 'delivery')
        if any(not isinstance(line.get(k), str) or not line[k].strip() for k in required):
            raise ValueError('dialogue requires a single speaker ID and exact line')
        if line['speaker'] in speakers and speakers[line['speaker']] != (line['language'], line['accent'], line['delivery']):
            raise ValueError('speaker assignment/voice changed')
        speakers[line['speaker']] = (line['language'], line['accent'], line['delivery'])
    words = sum(len(re.findall(r'\w+', line['text'])) for line in b['dialogue'])
    if words/2.2 + 1.2 > duration and words:
        raise ValueError('speech needs breath/reaction time: split exact lines or obtain an approved adaptation')
    if b['dialogue'] or b['visible_text']:
        from copy_bank import allowed_copy
        copy = dict(labels=b['visible_text'], lines=[d['text'] for d in b['dialogue']])
        bank = allowed_copy(dict(copy=copy, copy_approval=b.get('copy_approval')))
        if any(t not in bank for t in [*b['visible_text'], *[d['text'] for d in b['dialogue']]]):
            raise ValueError('exact B-roll copy needs bank/Max copy approval')
    mode = b['audio']
    off = mode in ('OFF', 'SEPARATE PASS')
    if off and b.get('music'):
        raise ValueError('native music conflicts with silent/separate audio mode')
    if not isinstance(b.get('music',[]),list) or any(not isinstance(e,dict) or set(e)!={'source','event','at'} or
               not e['source'] or not e['event'] or type(e['at']) not in (int,float) or not 0<=e['at']<=duration for e in b.get('music',[])):
        raise ValueError('music events require a source, event and synchronization time')
    return dict(mode=mode, native=not off, dialogue=b['dialogue'], voiceover=bool(b.get('voiceover')),
                ambience=[] if off else [dict(source='quiet room', event='steady room tone', at=0)],
                foley=[] if off else [dict(source='primary contact', event='soft contact sound', at=duration/2)],
                human_sounds=[], music=b.get('music', []))


def retry_plan():
    return [dict(failure_ru='Плывёт предмет или герой', group='identity/reference mapping', fix_ru='Проверить привязку одного опорного файла; остальные признаки сохранить.'),
            dict(failure_ru='Лишний жест или неверный контакт', group='action path', fix_ru='Упростить только путь одного движения; оставить начало и конец.'),
            dict(failure_ru='Дрожит камера или занята зона абзаца', group='camera', fix_ru='Заменить движение на неподвижную камеру; сохранить свет и реквизит.')]


def revise(plan, shot_id, group, changes):
    """Prepare one surgical retry; never carry approvals, never send it."""
    verify(plan)
    allowed = {'identity/reference mapping': {'entities','references'},
               'camera': {'camera'}, 'action path': {'initial','action','end','contact'},
               'lighting/style': {'visual'}, 'timing': {'duration'}, 'audio/dialogue': {'audio','dialogue'}}
    if group not in allowed or not changes or set(changes) - allowed[group]:
        raise ValueError('retry changes exactly one parameter group')
    b = deepcopy(plan['brief'])
    if shot_id not in {s['id'] for s in plan['shots']}:
        raise ValueError('retry shot must be selected')
    if group == 'identity/reference mapping':
        if any(not isinstance(value,list) for value in changes.values()):
            raise ValueError('identity/reference mapping requires explicit entity/reference lists')
        b.update(deepcopy(changes))
        if 'references' in changes and changes['references']:
            from broll_refs import bindings
            bindings(changes['references'],plan['routing']['model'],b['mode'])
    elif group in ('timing','lighting/style','audio/dialogue'):
        b.update(changes)
    else:
        ideas = deepcopy(b.get('ideas') or preset()['ideas'][:len(plan['ideas'])])
        shot = next(s for s in ideas if s['id']==shot_id)
        shot.update(changes)
        if group=='camera':
            camera([changes['camera']])
            shot['scores'][2] = 0 if changes['camera']=='static' else 2 if changes['camera'] in ('orbit','tracking','focus') else 1
        b['ideas'] = ideas
    b.pop('request_review',None)
    result = build(b)
    if result['sha256'] == plan['sha256']:
        raise ValueError('retry must change the selected parameter group')
    return result


def script_ranges(script):
    """Character offsets, not a claim of semantic correspondence or voice timing."""
    return [[m.start(),m.end()] for m in re.finditer(r'[^\s.!?;][^.!?;\n]*(?:[.!?;]+|(?=\n|$))',script)]


def script_binding(b, shot_id):
    script = b['script']
    if not script:
        return None, ''
    span = b.get('script_spans',{}).get(shot_id)
    if span is None and len(script_ranges(script)) == 1:
        span = [0,len(script)]
    if span is None:
        return None, ''
    if (not isinstance(span,list) or len(span)!=2 or any(type(v) is not int for v in span) or
            not 0 <= span[0] < span[1] <= len(script) or not script[span[0]:span[1]].strip()):
        raise ValueError('script_span must be an exact nonempty character range')
    if len(script_ranges(script)) > 1 and span == [0,len(script)]:
        raise ValueError('multi-phrase script needs a specific phrase range, not the entire script')
    return deepcopy(span), script[span[0]:span[1]]


def pending(plan):
    unresolved = ['Нерешённое '+x['field']+': '+str(x['value']) for x in constraints.normalize(plan['brief'])['unresolved']]
    if plan['brief']['script']:
        unresolved += ['Нерешённая привязка сценария: '+s['id'] for s in plan['shots'] if s['script_span'] is None]
    return unresolved


def plan_route(plan):
    result = route(plan['brief'])
    unresolved = pending(plan)
    if unresolved:
        result.update(preview_only=True, limitation_ru='Только preview. '+'; '.join(unresolved))
    if plan['brief'].get('hero'):
        result['preview_only'] = True
    return result


def build(answers):
    b = brief(answers)
    r = route(b)
    p = preset()
    count = b.get('shot_count', 1 if b['architecture'] in ('HERO SEQUENCE', 'REFERENCE EDIT') else 8)
    if b['architecture'] == 'HYBRID SAFE' and count > 10:
        raise ValueError('HYBRID SAFE allows 6–10 modular clips; choose MODULAR SAFE PACK for 11/12')
    if b['architecture'] == 'HERO SEQUENCE' and (count != 1 or not b.get('hero_reason') or not 8 <= b['duration'] <= 15):
        raise ValueError('hero sequence needs explicit editorial reason, one generation and 8–15 seconds')
    if b['architecture'] == 'REFERENCE EDIT':
        edit = b.get('edit', {})
        if not all(edit.get(k) for k in ('source', 'preserve', 'change', 'operation', 'audio', 'ending_state')) or b['mode'] not in ('edit', 'continuation'):
            raise ValueError('edit/continuation needs source, preserved/changed traits, operation, ending state and audio policy')
    idea_count = b.get('idea_count', max(14 if b['experiment']=='bold' else 10, count+2))
    if type(idea_count) is not int or not 10 <= idea_count <= 14:
        raise ValueError('provide 10–14 distinct ideas')
    ideas = constraints.prepare(b.get('ideas', p['ideas'][:idea_count]), b['constraints'])
    if len(ideas) != idea_count:
        raise ValueError('idea_count differs from actual ideas')
    sound = audio_spec(b, b['duration'])
    for s in ideas:
        span, phrase = script_binding(b, s['id'])
        if b['visible_text']:
            s['camera'] = 'static'
            s['scores'][2] = 0
        flags = dict(s.get('flags', {}))
        flags.update(readable_text=bool(b['visible_text'] or b.get('exact_ui')), lip_sync=bool(b['dialogue'] and not b.get('voiceover')))
        active_roles = {ref['role'] for ref in b['references'] if isinstance(ref,dict) and s['id'] in ref.get('shots',[]) and 'role' in ref}
        flags['many_reference_roles'] = len(active_roles) > 3
        s['risk'] = risk(*s['scores'], flags, s.get('reduction'))
        if s.get('reduction') and (s['reduction']['feature'] not in ('start_image','end_image') or b['mode'] not in ('I2V','FL2V') or
                                   s['reduction']['feature']=='end_image' and b['mode']!='FL2V'):
            raise ValueError('model risk reduction is not relevant to the selected mode')
        if b.get('exact_ui'):
            s['risk']['label'] = s['risk']['adjusted'] = 'HIGH'
        s.update(duration=b['duration'], ratio=b['ratio'], mode=b['mode'], audio=deepcopy(sound), handles=[.6, .6],
                 camera_moves=[s.get('camera', 'static')], actions=[s['action']], gestures=s.get('gestures', []),
                 thesis=b['topic'], script_span=span,
                 script_phrase=phrase, refs=[], phone_screen='unreadable', beat_count=1,
                 failure_ru=['Лишний текст или логотип', 'Неестественный контакт', 'Нет свободной зоны'],
                 free_zone=[.08, .08, .84, .58], direction='right', prop_hand='right')
        s['camera'] = camera(s['camera_moves'])
        s['edit'] = dict(cut='match cut' if 'transition' in s['tags'] else 'clean hold', usable=[.6, s['duration']-.6],
                         audio='remove' if not sound['native'] else 'duck', speed_ramp=None, optional=s['job'] in ('establish', 'transition'))
        s['fallback'] = None
        if s['risk']['label'] == 'HIGH':
            fallback = deepcopy(p['ideas'][0])
            fallback.update(id=s['id']+'-SAFE', job=s['job'], risk=risk(0, 1, 0))
            s['fallback'] = fallback
    shots = [deepcopy(ideas[0])] if count == 1 else select(ideas, count)
    if count == 1:
        shots[0]['fallback'] = dict(id='S01-SAFE', job=shots[0]['job'], action=p['ideas'][0]['action'], risk=risk(0, 1, 0))
        if b.get('sequence'):
            shots[0]['sequence'] = deepcopy(b['sequence'])
            if len(b['sequence'])>1:
                shots[0]['beat_count']=b.get('beat_count',min(len(b['sequence']),3))
                shots[0]['scores'][2]=3
                shots[0]['risk']['flags']['cross_cut_identity']=True
                shots[0]['risk']=risk(*shots[0]['scores'],shots[0]['risk']['flags'])
    if b.get('hero'):
        if b['architecture'] != 'HYBRID SAFE' or not isinstance(b['hero'], dict) or not b['hero'].get('reason'):
            raise ValueError('one optional hero needs a reason in HYBRID SAFE')
        capacity(b['hero']['duration'], b['hero'].get('beats', 1), len(b['hero'].get('shots', [])) or 1)
        if not 8 <= b['hero']['duration'] <= 15 or not b['hero'].get('fallback'):
            raise ValueError('hero requires supported duration and a modular fallback')
        r['preview_only'] = True  # advanced sequence is not an established transport contract
    c = bible(ideas, b)
    result = dict(version=1, brief=b, routing=r, ideas=ideas, shots=shots, continuity=c,
                  selected_background=next((s['id'] for s in shots if s['risk']['label']=='LOW' and s['camera_moves']==['static']), None),
                  retry=retry_plan(), production_approved=False, auto_spend=False,
                  image_first=['Чистые якоря повторяющихся сущностей', 'Одобрение библии постоянства', 'Независимые ключевые кадры', 'QA и одобрение SHA каждого кадра', 'Анимация через отдельные денежные ворота'],
                  missing=[QUESTIONS[k] for k in QUESTIONS if k in b['assumptions']])
    result['routing'] = plan_route(result)
    checked = check(result)
    if checked['status'] == 'FAIL':
        raise ValueError('B-roll plan: ' + ', '.join(checked['issues']))
    result['sha256'] = digest(result)
    return result


def check(p):
    try:
        return _check(p)
    except (KeyError,TypeError,ValueError,IndexError) as exc:
        return dict(status='FAIL', issues=['malformed_plan: '+str(exc)], visual_quality='requires_human_viewing')


def _check(p):
    issues = []
    required = ('brief', 'routing', 'ideas', 'shots', 'continuity', 'retry', 'image_first', 'missing')
    if any(k not in p for k in required):
        return dict(status='FAIL', issues=['required_plan_section'])
    if p.get('sha256') and digest({k:v for k,v in p.items() if k!='sha256'}) != p['sha256']:
        issues.append('plan_sha_changed')
    b = p['brief']
    if not 6 <= len(p['shots']) <= 12 and not (len(p['shots'])==1 and b['architecture'] in ('HERO SEQUENCE','REFERENCE EDIT')):
        issues.append('architecture_shot_count')
    if not 10 <= len(p['ideas']) <= 14:
        issues.append('idea_count')
    issues += diversity(p['ideas'])
    if len(p['shots']) != 1:
        issues += diversity(p['shots'], full=len(p['shots'])>=8)
        if not valid_mix(p['shots']):
            issues.append('raw_risk_mix')
    if plan_route(p) != p['routing']:
        issues.append('routing_changed')
    issues += constraints.issues(p)
    try:
        if bible(p['ideas'], b) != p['continuity']:
            issues.append('continuity_drift')
        expected_audio = audio_spec(b, b['duration'])
    except (ValueError, KeyError, TypeError):
        issues.append('continuity_or_audio')
    ids = {s['id'] for s in p['ideas']}
    for s in p['shots'] + p['ideas']:
        if s['audio'] != locals().get('expected_audio') or s['mode'] != b['mode'] or s['ratio'] != b['ratio'] or s['duration'] != b['duration']:
            issues.append('shot_brief_contract')
        if s['id'] not in ids or s['job'] not in JOBS or any(not s.get(k) for k in ('initial', 'action', 'end', 'contact', 'reason_ru', 'framing', 'thesis')):
            issues.append('physical_path_or_editorial_job')
        if s['thesis'] != b['topic'] or (s['script_span'],s['script_phrase']) != script_binding(b,s['id']):
            issues.append('script_binding')
        if s['direction'] != p['continuity']['direction']['travel'] or s['prop_hand'] != p['continuity']['direction']['hand']:
            issues.append('spatial_continuity')
        if len(s['actions']) != 1 or s['actions'][0] != s['action'] or len(s['gestures']) > 1 or any(g not in ('tap','swipe','scroll') for g in s['gestures']):
            issues.append('one_action_or_gesture')
        try:
            capacity(s['duration'], s['beat_count'], len(s.get('sequence', [])) or 1)
            if s.get('sequence'):
                from broll_prompts import timeline
                timeline(s)
            if camera(s['camera_moves'], s.get('camera_reason')) != s['camera']:
                issues.append('camera_prose_conflict')
            recalculated = risk(*s['scores'], s['risk']['flags'], s['risk'].get('reduction'))
            if b.get('exact_ui'):
                recalculated.update(label='HIGH', adjusted='HIGH')
            if recalculated != s['risk']:
                issues.append('risk_changed')
        except ValueError:
            issues.append('generation_load')
        if s['risk']['label'] == 'HIGH' and (not s['fallback'] or s['fallback']['job'] != s['job'] or s['fallback']['risk']['label'] == 'HIGH'):
            issues.append('high_without_fallback')
        if len(s['handles']) != 2 or any(type(h) not in (int,float) or not .4 <= h <= .8 for h in s['handles']):
            issues.append('edit_handles')
        if s['edit']['usable'] != [s['handles'][0], s['duration']-s['handles'][1]] or s['edit']['speed_ramp'] and not s.get('speed_ramp_reason'):
            issues.append('edit_region')
        if b['purpose'] == 'wall_text_background' and (s['phone_screen'] != 'unreadable' or s['audio']['native'] or not s['free_zone']):
            issues.append('wall_text_profile')
        if b['visible_text'] and (len(b['visible_text']) != 1 or s['camera_moves'] != ['static'] or not b.get('text_surface') or not b.get('clean_fallback')):
            issues.append('exact_text_surface')
    unresolved = pending(p)
    return dict(status='FAIL' if issues else 'HOLD' if unresolved else 'PASS', issues=sorted(set(issues)),
                unresolved=unresolved, visual_quality='requires_human_viewing')


def verify(p, allow_preview=False):
    result = check(p)
    if result['status'] not in (('PASS','HOLD') if allow_preview else ('PASS',)) or not p.get('sha256'):
        raise ValueError('invalid/stale B-roll plan: ' + ', '.join(result['issues']+result.get('unresolved',[])))
    return p


def report(p):
    from broll_report import render
    return render(p)
