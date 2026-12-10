"""Deterministic UGC clip order through the existing local montage renderer."""
from pathlib import Path
import math

from core import write_json, read_json
from lesson_models import digest, sha
from ugc_refs import local_path


CLIP_SLACK = 0.1  # Seedance returns N + 0.08 s
AFTER_SPEECH = 0.75  # seconds kept after the last word, the planned tail


def check_clip(row, clip):
    """Verify real media plus SHA-bound human observations; no ASR quality claim."""
    import vif_edit as E
    from ugc_story import validate_item
    if row.get('preview_reason'):
        raise ValueError('preview-only clip cannot be approved for production')
    batch = read_json(local_path(row['batch']))
    item = batch['items'][0]
    actual = validate_item(item)
    for key in ('id', 'speech', 'delivery', 'duration', 'broll', 'prompt', 'input_map'):
        if actual[key] != row[key]:
            raise ValueError('clip package differs from current request: ' + key)
    if item['request_plan_sha256'] != row['request_plan_sha256'] or batch['request_sha256'] != row['request_sha256']:
        raise ValueError('clip production request changed')
    file = local_path(clip['path'])
    if not file.is_file() or sha(file) != clip.get('sha256'):
        raise ValueError('clip file missing or SHA changed')
    info = E.probe(file)
    duration = info.get('duration')
    if (type(duration) not in (int, float) or not math.isfinite(duration)
            or abs(duration - row['duration']) > CLIP_SLACK or not info.get('video')
            or (not row['broll'] and not info.get('audio'))):
        raise ValueError('clip duration/video/native audio does not match the plan')
    qa_path = local_path(clip['qa_file'])
    qa = read_json(qa_path)
    if (not isinstance(qa, dict) or qa.get('sha256') != clip['sha256'] or qa.get('reviewer') not in ('max', 'human') or not qa.get('evidence')
            or qa.get('request_sha256') != row['request_sha256'] or qa.get('speech') != row['speech']
            or qa.get('delivery') != row['delivery'] or qa.get('no_extra_speech') is not True
            or qa.get('continuity') is not True or qa.get('ui_exact') is not True or qa.get('no_extra_text') is not True):
        raise ValueError('current clip speech/visual QA required')
    if row['broll']:
        if qa.get('visible_lips_closed') is not True or qa.get('audio_silent') is not True:
            raise ValueError('B-roll must have no speech, visible talking or audible sound')
    else:
        start, end = qa.get('speech_start'), qa.get('speech_end')
        if (qa.get('phrase_complete') is not True or
                any(type(x) not in (int, float) or not math.isfinite(x) for x in (start, end)) or not 0 <= start < end < duration):
            raise ValueError('verified speech must finish before the cut')
        if row['delivery'] == 'VOICEOVER' and qa.get('visible_lips_closed') is not True:
            raise ValueError('visible talking during VOICEOVER')
    return dict(id=row['id'], path=str(file), sha256=clip['sha256'], duration=row['duration'],
                request_sha256=row['request_sha256'], qa_sha256=sha(qa_path))


def cut_point(row, clip):
    """Hard cut after the complete phrase; the lesson keeps 0.5–1 s after speech, the planned tail may be much longer."""
    qa = read_json(local_path(clip['qa_file']))
    return round(min(row['duration'], qa['speech_end'] + AFTER_SPEECH), 3)


def assemble(pack, clips, model, out, render=False):
    import vif_edit as E
    if pack.get('sha256') != digest({k: v for k, v in pack.items() if k not in ('sha256', 'path')}):
        raise ValueError('production package changed')
    rows = [r for r in pack['clips'] if r['model'] == model and not r['broll']]
    if not rows or [r['id'] for r in rows] != [r.get('id') for r in clips]:
        raise ValueError('clips must match exactly one complete model branch in order')
    inputs, total = [], 0
    for row, clip in zip(rows, clips):
        checked = check_clip(row, clip)
        cut = cut_point(row, clip)
        inputs.append(dict(path=checked['path'], **{'in': 0, 'out': cut}, provenance=checked))
        total = round(total + cut, 3)
    target = local_path(out) / ('UGC-ASSEMBLY-' + pack['sha256'][:12] + '-' + model)
    # Existing talking_presenter has sequential native audio and no obligatory ending.
    timeline = E.build_timeline('talking_presenter', dict(id='ugc-story', clips=inputs, script={}, labels=[]), target)
    if (E.validate_timeline(timeline) or abs(timeline['duration'] - total) > 0.01 or
            [timeline['sources'][v['src']]['path'] for v in timeline['video']] != [c['path'] for c in inputs] or
            len(timeline['audio']) != len(inputs)):
        raise ValueError('assembly order, duration or native audio mismatch')
    timeline.update(ugc_story_sha256=pack['sha256'])
    write_json(target / 'timeline.json', timeline)
    result = dict(timeline=str(target / 'timeline.json'), duration=total, clips=len(inputs), rendered=False,
                  production=pack, inputs=clips, model=model)
    if render:
        rendered = E.render(timeline, target)
        info = E.probe(rendered['video'])
        if not info.get('audio') or not info.get('video') or abs(info['duration'] - total) > 0.05:
            raise ValueError('rendered story duration/audio failed verification')
        result.update(rendered, rendered=True, sha256=sha(rendered['video']))
    write_json(target / 'assembly.json', result)
    return result
