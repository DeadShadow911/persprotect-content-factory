"""Whole-text TTS binding and voice identity checks, repeated at the send boundary."""
from lesson_models import digest, sha, AUDIO

TTS_MODELS = set(AUDIO) | {'elevenlabs', 'text2speech'}  # legacy aliases remain guarded
SPEECH_FIELDS = {'dialogue','text','speech','spoken','transcript','script','speech_text'}


def spoken_payload(item):
    """Every speech-bearing route uses this parser; unknown audio never falls through."""
    params=item.get('params') or {}
    has_speech=bool(SPEECH_FIELDS & (set(params) | set(item)))
    if item.get('model') not in TTS_MODELS:
        if item.get('kind')=='audio' or has_speech:
            raise ValueError('unknown speech route requires a verified speech field contract')
        return None
    allowed={'dialogue'} if item['model'] in ('elevenlabs_v4','elevenlabs') else set()
    if SPEECH_FIELDS & set(item) or (SPEECH_FIELDS & set(params))-allowed or 'prompt' in params:
        raise ValueError('unbound spoken field in TTS request')
    if 'dialogue' in params:
        rows=params['dialogue']
        if item.get('prompt') or not isinstance(rows,list) or not rows:
            raise ValueError('one explicit TTS dialogue surface required')
        if any(not isinstance(r,dict) or set(r)-{'text','voice_id','voice_type'} or
               r.get('voice_type','preset') not in ('preset','element') or
               not isinstance(r.get('text'),str) or not r['text'].strip() or not r.get('voice_id') for r in rows):
            raise ValueError('TTS dialogue needs explicit text/voice_id turns')
        return ' '.join(r['text'] for r in rows)
    prompt=item.get('prompt')
    if not isinstance(prompt,str) or not prompt.strip():raise ValueError('TTS needs approved spoken text')
    return prompt


def speech_lines(script):
    from lesson_avatar import stage
    stage(script, 'dubbing', {'video': 'validation-only'})
    return script['lines'] + [script['ctas'][script['selected_cta']]]


def validate_clone(item):
    if item.get('model') not in TTS_MODELS:
        return
    from refs import check_file_identity
    references = item.get('media', {}).get('audio_references', [])
    if isinstance(references, str): references = [references]
    approval = item.get('voice_reference_approval')
    for path in references:
        declaration = None
        if approval:
            if (approval.get('sha256') != sha(path) or not approval.get('evidence')
                    or approval.get('roles_by') != 'human' or not approval.get('source', '').startswith('own:')
                    or approval.get('allowed_roles') != ['identity']):
                raise ValueError('voice identity approval missing/stale; own origin and human identity decision required')
            declaration = approval
        # Hash provenance takes precedence over even a fresh human declaration.
        check_file_identity(path, declaration=declaration)


def validate(item, output=None):
    prompt=spoken_payload(item)
    if prompt is None:return
    validate_clone(item)
    script = item.get('speech_script')
    approval = item.get('copy_approval')
    if item.get('recipe') == 'voice_design' and not script:
        raise ValueError('voice design requires its approved script snapshot')
    if script:
        lines = speech_lines(script)
        expected_copy = dict(story=' '.join(script['lines']), cta=lines[-1])
        if not approval or approval.get('copy') != expected_copy or approval.get('sha256') != digest(expected_copy) or approval.get('evidence') != script['approval_evidence']:
            raise ValueError('TTS copy approval differs from approved script')
    elif output and output.get('script'):
        script = output['script']
        segment=item.get('segment') or item.get('stage','').removeprefix('voice_')
        spoken = script.get('segments', {}).get(segment) or script.get('spoken')
        if not spoken: raise ValueError('missing spoken output projection')
        lines = [spoken]
    else:
        from lint import strings
        from prompt_builder import load_presets, AWARENESS
        copy = item.get('copy') or (approval or {}).get('copy')
        if not copy: raise ValueError('TTS requires bank copy or approved script')
        lines = [t for _, t in strings(copy, '') if t]
        if approval:
            if not approval.get('evidence') or approval.get('copy') != copy or approval.get('sha256') != digest(copy):
                raise ValueError('TTS copy approval missing/stale')
        else:
            from copy_bank import fragments
            bank = fragments()
            if any(t not in bank for t in lines): raise ValueError('TTS speech is not bank-authored')
    normalize = lambda text: ' '.join(text.split())
    if not lines or normalize(prompt) != normalize(' '.join(lines)):
        raise ValueError('TTS prompt differs from the complete approved spoken text')
