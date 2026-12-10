"""Actual-clip QA and the Max-only bridge to the existing wall-text registry."""
from copy import deepcopy

from broll import ROOT, local
from broll_refs import decision
from broll_request import validate_item
from core import read_json
from provider_request import file_sha, digest

CHECKS = ('full_clip_viewed', 'physics', 'anatomy', 'continuity', 'free_zone', 'no_text_or_logos', 'no_extra_speech', 'closed_lips')


def stable_evidence(qa):
    """Discard only OCR scratch paths; retain every hash, text, status and fact."""
    result = deepcopy(qa)
    for sample in result['inspection']['samples']:
        for attempt in sample['ocr']['ocr_attempts']:
            attempt.pop('image', None)
    return result


def clip_qa(request_data, spec):
    import hf_cli as H
    import jobs
    from wall_text_broll import inspect_file, absence_evidence
    from anim_qa import probe
    batch_file = local(spec['batch'])/'batch.json'
    batch, _ = H.load_gen_batch(batch_file.parent)
    item = batch['items'][spec.get('index',0)]
    validate_item(item)
    preview = request_data['request_preview']
    from provider_request import review_document, check_text
    payload = dict(prompt=item['prompt'],**item['params'],**item['media'])
    if review_document(item,payload) != preview:
        raise ValueError('request-preview changed since preparation')
    check_text(item['model'],payload,item)
    if item.get('request_review',{}).get('request_sha256') != preview['request_sha256']:
        raise ValueError('clip request differs from the exact reviewed request')
    media = read_json(batch_file.parent/'media.json',{}).get(str(item['index']))
    journal = jobs.load_jobs(batch_file.parent,H._mini(batch))
    file = H.verify_source(batch_file.parent,item,media,journal)
    file = local(file)
    if local(spec['file']) != file or file_sha(file) != spec['observations']['sha256']:
        raise ValueError('clip SHA/path does not match request/job observations')
    sha = file_sha(file)
    facts = spec['observations']
    if set(facts.get('checks',{})) != set(CHECKS) or not facts.get('by') or not facts.get('evidence'):
        raise ValueError('full-clip named observations required; sampled OCR cannot replace viewing')
    checked = inspect_file(file,spec.get('crop'),ROOT)
    if (not checked.get('full_decode') or checked['sha256'] != sha or len(checked['samples']) != 7 or
            len({s['frame_sha256'] for s in checked['samples']}) < 2 or
            any(not absence_evidence(s['ocr']) for s in checked['samples'])):
        raise ValueError('every OCR attempt must pass; unavailable is never PASS')
    shot = next(s for s in item['broll_contract']['plan']['shots'] if s['id']==item['broll_contract']['shot'])
    issues = [k for k,v in facts['checks'].items() if v is not True]
    meta = checked['metadata']
    if abs(meta['duration_s']-shot['duration']) > max(.1,1/meta['fps']):
        issues.append('duration')
    for key,planned in zip(('stable_start_s','stable_end_s'),shot['handles']):
        if type(facts.get(key)) not in (int,float) or not .4 <= facts[key] <= meta['duration_s']/2 or facts[key] < planned-.05:
            issues.append(key)
    info = probe(file)
    if not shot['audio']['native'] and any(s.get('codec_type')=='audio' for s in info.get('streams',[])):
        issues.append('native_audio_not_off')
    expected = [d['text'] for d in shot['audio']['dialogue']]
    if facts.get('spoken_text',[]) != expected:
        issues.append('extra_or_changed_speech')
    if spec.get('repeat') not in (None,'loop','pingpong'):
        raise ValueError('explicit repeat policy required')
    target_duration = spec.get('target_duration') or item['broll_contract']['plan']['brief'].get('edit_duration') or meta['duration_s']
    if meta['duration_s'] < target_duration and not spec.get('repeat'):
        issues.append('clip_too_short_without_repeat')
    if spec.get('repeat') or spec.get('crop'):
        d = spec.get('usage_decision',{})
        decision(d,sha)
        if d.get('repeat') != spec.get('repeat') or d.get('crop') != spec.get('crop'):
            issues.append('unapproved_repeat_or_crop')
        if spec.get('repeat') and facts.get('seam') != 'reviewed':
            issues.append('seam_unverified')
    if file_sha(file) != sha:
        raise ValueError('clip changed during QA')
    return dict(status='FAIL' if issues else 'PASS', issues=issues, file=str(file), sha256=sha, inspection=checked,
                request_sha256=preview['request_sha256'], job_id=media['job_id'], model=item['model'],
                spec=deepcopy(spec), request_data=deepcopy(request_data), production_approved=False,
                machine=['decode','duration','sampled_ocr','audio_streams'], human=facts,
                limitation_ru='OCR проверяет выборочные кадры; полный просмотр и стык подтверждает человек.')


def register_clip(qa, approval, ident, by, evidence):
    if qa['request_data']['request']['broll_contract']['plan']['brief']['purpose'] != 'wall_text_background':
        raise ValueError('background registration requires the explicit wall_text_background profile')
    if by != 'max' or not evidence or approval.get('evidence') != evidence:
        raise ValueError('registration requires --by max and his exact words')
    decision(approval,qa['sha256'])
    if qa['status'] != 'PASS' or qa['issues'] or file_sha(local(qa['file'])) != qa['sha256']:
        raise ValueError('current clip QA PASS required')
    replay = clip_qa(qa['request_data'],qa['spec'])
    if stable_evidence(replay) != stable_evidence(qa):
        raise ValueError('clip QA/provenance changed before registration')
    from wall_text_broll import add
    # The existing official command implementation is the only writer of its registry.
    return add(ident,qa['file'],source='B-roll request '+qa['request_sha256']+'; job '+qa['job_id'],
               generated_by=qa['model'],by=by,evidence=evidence,crop=qa['spec'].get('crop'),root=ROOT)
