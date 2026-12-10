"""Physical states are carried between clips, rather than replaying the first action."""
from copy import deepcopy

FIELDS = {'pose', 'emotion', 'hands', 'phone', 'screen'}


def progress(parts):
    state = dict(pose='seated, facing camera', emotion='neutral attentive', hands='resting beside phone',
                 phone='upright on table', screen='approved first screen unchanged')
    changes = [dict(hands='left index beside screen', emotion='engaged'),
               dict(hands='both hands resting on table', pose='seated, leaning slightly forward'),
               dict(pose='seated upright', emotion='warm relaxed'),
               dict(hands='right palm open beside phone', emotion='calm'),
               dict(hands='both hands resting beside phone', pose='seated, small nod completed')]
    for i, part in enumerate(parts):
        before = deepcopy(state)
        beat=part['visual'].get('beat_id')
        authored=part['visual'].setdefault('authored_action',part['visual']['action'])
        steps={'establish':dict(phone='held upright facing camera',hands='both hands holding phone'),
               'place':dict(phone='upright on table',hands='right hand beside phone, left palm at base'),
               'point':dict(hands='left index beside screen'),
               'detail':dict(hands='both hands resting on table'),
               'finish':dict(pose='seated, small nod completed',emotion='calm')}
        continuing=part.get('continuation_piece',0)>0
        if continuing:
            state['pose']='seated upright' if before['pose']!='seated upright' else 'seated, leaning slightly forward'
        elif beat:
            if beat=='place' and before['phone']!='held upright facing camera': raise ValueError('place beat requires the previously held phone')
            if beat=='detail' and before['hands']!='left index beside screen': raise ValueError('detail beat requires the previous pointing gesture')
            state.update(steps[beat])
        else:
            state.update(changes[min(i, len(changes)-1)])
        if state == before:
            state['emotion'] = 'attentive' if before['emotion'] != 'attentive' else 'calm'
        part['state_in'], part['state_out'] = before, deepcopy(state)
        delta = '; '.join(k + ': ' + state[k] for k in sorted(FIELDS) if state[k] != before[k])
        part['visual']['action'] = authored if beat and not continuing else 'Continuing the previous physical state, the demonstrator moves to ' + delta + '.'
        base=part['visual'].setdefault('scene_opening',part['visual']['opening'].split('; continuation state:')[0])
        part['visual']['opening'] = base + '; ' + describe(before)
        part['visual']['end_state'] = describe(state) + '.'
    validate(parts)
    return parts


def describe(state):
    return '; '.join(k + ': ' + state[k] for k in sorted(FIELDS))


def validate(parts):
    for i, part in enumerate(parts):
        for key in ('state_in', 'state_out'):
            if set(part.get(key, {})) != FIELDS or any(not isinstance(v, str) or not v for v in part[key].values()):
                raise ValueError('complete physical continuity state required')
        if part['state_in'] == part['state_out']:
            raise ValueError('story state must progress')
        if i and part['state_in'] != parts[i-1]['state_out']:
            raise ValueError('part resets the previous physical state')
    return True
