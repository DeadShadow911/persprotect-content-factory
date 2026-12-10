"""Separate lesson-8 compilers over captured HF fields; no invented asset tags."""
from copy import deepcopy
import math

from ugc_refs import catalogue, images_only, select
from ugc_timing import words, split_exact, kling_duration, seedance_duration

NEGATIVE = ('blur, distort, low quality, watermark, text overlay, subtitles, identity drift, face change, '
            'costume change, morphing, crossfade, frozen frame, cartoon, anime, 3D render')


def check_length(prompt, model):
    limit = 2000 if model == 'seedance_2_0' else 2500
    if not isinstance(prompt, str) or len(prompt) > limit:
        raise ValueError(f'complete {model} prompt exceeds {limit} characters; split unchanged speech')
    images_only(prompt)
    return len(prompt)


def quote(text):
    for opening, closing in [('“', '”'), ('«', '»'), ('"', '"')]:
        if opening not in text and closing not in text:
            return opening + text + closing
    raise ValueError('speech quotation needs a reviewed unambiguous delimiter; no text was changed')


def input_line(r):
    if r['role'] == 'UI':
        # Machine field names (screen_sha256, funnel) mean nothing to a video model: say what the file is.
        return (f"{r['alias']} — UI: this image is the exact content of the phone screen; keep every word, button "
                f"and layout identical and readable; ignore {', '.join(r['ignore']) or 'unassigned features'}.")
    return (f"{r['alias']} — {r['role']}: preserve {', '.join(r['preserve']) or 'no controlled features'}; "
            f"ignore {', '.join(r['ignore']) or 'unassigned features'}.")


def input_prose(refs):
    if [r['role'] for r in refs['direct']] == ['START FRAME']:
        return ('Use the attached image as the exact first frame. Preserve face, hair, clothing, room, light '
                'and the phone screen with every word unchanged; one demonstrator only.')
    parts = [input_line(r) for r in refs['direct']]
    parts.append('Each file controls only its listed features. Ignore board grids, repeated views and studio backgrounds; one demonstrator only.')
    return ' '.join(parts)


def compile_prompt(card, part, target, refs, broll=False, check=True):
    model = target['model']
    seedance = model == 'seedance_2_0'
    visual = part['visual']
    timing = part['timings']['seedance' if seedance else 'kling']
    duration = 4 if broll and seedance else 3 if broll else timing['duration']
    language = catalogue()['language_names'][card['speech']['language']]
    delivery = card['speech'].get('delivery', 'natural')
    on_camera = part['delivery'] == 'ON CAMERA' and not broll
    dialogue = '' if broll else quote(part['text'])
    roles = input_prose(refs)
    if seedance:
        opening = ('Continue the approved first frame without redesign.' if refs['first_frame']['status'] != 'OMITTED'
                   else 'Opening: ' + visual['opening'] + '.')
        voice = 'Dialogue — the demonstrator' if on_camera else 'Voiceover'
        prompt = (roles + ' ' + opening + ' ' + f"0–{duration}s: {visual['action']} "
                  f"{visual['framing']}, {visual['camera']}. ")
        if broll:
            prompt += 'Silent B-roll: no dialogue, narration or visible talking; lips rest closed. No audio. '
        else:
            # Beats where the hands rest or point without contact have no hand sounds to hear.
            hands = '' if visual.get('beat_id') in ('finish', 'point', 'detail') else ', gentle hand contact sounds'
            prompt += (f"{timing['speech_start']}–{timing['speech_end']}s: {voice}, {delivery}, {language}: {dialogue} "
                       f'Audio: warm close voice, quiet room tone{hands}; no music or other voices. ')
            if not on_camera:
                prompt += 'Visible lips remain naturally closed; no talking. '
        prompt += ('Available room light, ordinary smartphone texture. ' + visual['end_state'] +
                   ' Hold after speech. Keep face and UI unchanged; no captions, added text or grid; natural hands.')
        params = dict(duration=duration, aspect_ratio=target['ratio'], mode='std', generate_audio=not broll, resolution='720p')
        others = [r['file'] for r in refs['direct'] if r['role'] != 'START FRAME']
        media = {'image_references': others} if others else {}
        frame = next((r for r in refs['direct'] if r['role'] == 'START FRAME'), None)
        if frame:
            media = dict(start_image=[frame['file']], **media)
    else:
        if model == 'kling3_0':
            # I2V golden rule: never re-describe the appearance or setting.
            opening = 'Use attached image as first-frame anchor. Preserve face, clothing, room and approved UI.'
        else:
            opening = roles + ' Opening: ' + visual['opening'] + '.'
        prompt = opening + ' ' + visual['action'] + ' '
        if broll:
            prompt += 'No dialogue or voiceover. Visible lips remain naturally closed. '
        else:
            if timing.get('vocalization_seconds'):
                prompt += f"A brief {card['speech']['vocalization']} for {timing['vocalization_seconds']}s before the line. "
            else:
                prompt += 'Speech starts at 0:00. '
            if on_camera:
                prompt += f'Character A leans slightly toward the camera. [Character A: warm, {delivery}, {language}]: {dialogue} '
            else:
                prompt += f'[Voiceover: warm, {delivery}, {language}]: {dialogue} Visible lips remain naturally closed; no talking. '
        prompt += f"Camera: {visual['camera']}. "
        if not broll:
            prompt += 'Room ambient tone. No music, clean dialogue priority. No extra dialogue or background voices. '
        prompt += visual['end_state'] + ' Short physical hold. '
        # Captured HF Kling has no separate negative_prompt field.
        prompt += 'Single continuous take. No cuts. '
        prompt += 'No dialogue. Preserve identity and outfit.' if broll else 'No face drift.'
        params = dict(duration=duration, aspect_ratio=target['ratio'], mode='std', sound='off' if broll else 'on')
        media = {('start_image' if model == 'kling3_0' else 'image_references'): [r['file'] for r in refs['direct']]}
    if check:
        check_length(prompt, model)
    return dict(prompt=prompt, params=params, media=media, length=len(prompt), duration=duration)


def custom_multishot(shots):
    """Reviewable fal-style custom preview only; not an HF wire contract."""
    if not 3 <= len(shots) <= 4:
        raise ValueError('builder custom sweet spot is 3–4 motivated shots')
    output, seen = [], set()
    for index, shot in enumerate(shots):
        if shot.get('camera') not in catalogue()['camera'] or not shot.get('information') or shot['information'] in seen:
            raise ValueError('each shot needs new information and exactly one camera treatment')
        seen.add(shot['information'])
        text = shot.get('text', '')
        duration = kling_duration(words(text)) if text else shot.get('duration', 1)
        if type(duration) is not int or duration < 1 or (text and shot.get('duration', duration) != duration):
            raise ValueError('custom shot duration must follow its exact speech')
        if shot.get('insert') and shot.get('delivery') != 'VOICEOVER':
            raise ValueError('insert requires VOICEOVER')
        prompt = ('Use the approved first-frame anchor. ' if index == 0 else 'Continuing the action, ')
        prompt += f"Character A: {shot['action']} Camera: {shot['camera']}. Room tone; phone UGC. "
        if text:
            prompt += ('[Voiceover]: ' if shot.get('delivery') == 'VOICEOVER' else '[Character A]: ') + quote(text)
        else:
            prompt += 'No dialogue; lips closed.'
        if len(prompt) >= 512:
            raise ValueError('custom shot prompt must be under 512 characters')
        images_only(prompt)
        output.append(dict(prompt=prompt, duration=duration))
    if sum(r['duration'] for r in output) > 10:
        raise ValueError('custom shots exceed the builder 10-second total')
    return dict(multi_prompt=output, duration=sum(r['duration'] for r in output), preview_only=True,
                reason='fal custom syntax is not a confirmed Higgsfield send contract')


def packages(card, manifest):
    """Use one common split, including character-budget splits, for both models."""
    from ugc_story import verify_card, reference_plan
    verify_card(card)
    result, final_parts = [], []
    for original in card['parts']:
        bindings = {t['model']: select(manifest, original, t['model'], t['ratio']) for t in card['models']}
        for refs in bindings.values():
            # The approved UI has to be the actual selected funnel state.
            from ugc_refs import inspect_manifest
            ui = next(a for a in inspect_manifest(manifest)['assets'] if a['id'] == refs['masters'][1])
            from core import read_json
            raw=read_json(__import__('pathlib').Path(manifest))
            node=next((n for n in raw.get('reference_plan',{}).get('nodes',[]) if n['id']==ui['id']),None)
            link=ui['controls'].get('first_screen_sha256',ui['controls'].get('screen_sha256'))
            if (ui['controls'].get('funnel') != card['product']['funnel'] or link != card['product']['first_screen_sha256']):
                raise ValueError('UI anchor is not the selected funnel first screen')
            first = card['product']['first_screen']
            expected=node['exact_text'] if node else [first['text'], *first.get('options', [])]
            if ui['qa']['exact_text'] != expected or (node and ui['controls']['screen_sha256']!=node['screen_sha256']):
                raise ValueError('UI inspection text differs from the exact selected first screen')
        def with_text(text):
            part = deepcopy(original)
            part['text'] = text
            if 'kling' in part['timings']:
                part['timings']['kling']['duration'] = kling_duration(words(text), part['timings']['kling'].get('vocalization_seconds', 0))
            if 'seedance' in part['timings']:
                part['timings']['seedance'] = seedance_duration(text, card['speech'].get('delivery', 'natural'))
            return part
        def fits(text):
            try:
                part = with_text(text)
                for target in card['models']:
                    compiled = compile_prompt(card, part, target, bindings[target['model']], check=False)
                    if compiled['length'] > (2000 if target['model'] == 'seedance_2_0' else 2500):
                        return False
                return True
            except ValueError:
                return False
        pieces = [original['text']] if fits(original['text']) else split_exact(original['text'], words(original['text']), fits)
        if len(pieces) > 1 and card['speech']['mode'] == 'short':
            raise ValueError('short line exceeds the complete prompt budget; explicitly select split mode')
        if len(pieces) > 1 and any(t['duration'] is not None for t in card['models']):
            raise ValueError('character-budget split changes duration; select derived durations in the brief')
        for piece_index, text in enumerate(pieces):
            part = with_text(text)
            part.update(number=len(final_parts)+1, source_part=original['number'],
                        start=original['start'] + sum(map(len, pieces[:piece_index])),continuation_piece=piece_index)
            part['end'] = part['start'] + len(text)
            if piece_index and 'kling' in part['timings']:
                part['timings']['kling'].update(vocalization_seconds=0, speech_start=0, duration=kling_duration(words(text)))
            final_parts.append(part)
            if len(pieces)>1 or any(p['number']!=p['source_part'] for p in final_parts):
                from ugc_continuity import progress
                progress(final_parts)
            for target in card['models']:
                refs = bindings[target['model']]
                for broll in ([False, True] if card['recording'].get('broll') else [False]):
                    compiled = compile_prompt(card, part, target, refs, broll)
                    iid = f"P{part['number']:03d}-{target['model']}" + ('-broll' if broll else '')
                    contract = dict(version=1, card=card, manifest_path=refs['manifest_path'],
                                    manifest_sha256=refs['manifest_sha256'], clip_id=iid)
                    request = dict(model=target['model'], prompt=compiled['prompt'], params=compiled['params'], media=compiled['media'],
                                   ratio=target['ratio'], copy=card['copy'], copy_approval=card['speech'].get('copy_approval'), recipe='ugc_story',
                                   reference_roles={r['alias']: 'identity' for r in refs['direct']}, ugc_contract=contract)
                    result.append(dict(id=iid, model=target['model'], number=part['number'], source_part=original['number'], broll=broll,
                                       speech='' if broll else text, delivery='SILENT' if broll else part['delivery'],
                                       settings=dict(surface=target['surface'], generation_mode='I2V' if refs['first_frame']['status'] != 'OMITTED' else 'image reference',
                                                     ratio_control=refs['ratio_control'], **compiled['params']),
                                       input_map=refs, prompt=compiled['prompt'], prompt_length=compiled['length'],
                                       prompt_limit=2000 if target['model'] == 'seedance_2_0' else 2500,
                                       request=request, visual=dict(part['visual'], lips='closed') if broll else part['visual'], duration=compiled['duration'],
                                       timing={} if broll else part['timings']['seedance' if target['model'] == 'seedance_2_0' else 'kling'],
                                       preview_reason=target['preview_reason'] or refs['preview_reason'],
                                       limitations=['native speech, lip-sync, identity and UI quality require actual video QA',
                                                    'timestamp instructions are not deterministic editing', 'new story needs Max request review']))
    if ''.join(p['text'] for p in final_parts) != card['speech']['text']:
        raise ValueError('production split lost source text')
    scale = {} if card['brief']['scale'] == 'decide' else card['brief']['scale']
    ref_plan = reference_plan(final_parts, scale)
    for row in result:
        row['reference_plan'] = ref_plan
        from ugc_refs import require_character_mode
        row['continuity_masters'] = require_character_mode(row['input_map'], ref_plan['character_mode'])
    return result
