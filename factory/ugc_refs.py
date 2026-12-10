"""Input contract for lesson 8A/8B. No image creation and no automatic approvals."""
from copy import deepcopy
from pathlib import Path
import re

from core import read_json
from lesson_models import digest, sha

ROOT = Path(__file__).resolve().parent
CHARACTER = {'CHARACTER', 'CHARACTER BOARD', 'CHARACTER FACE', 'CHARACTER BODY'}
CHECKS = {'visible', 'sharp', 'anatomy', 'not_mirrored', 'no_extra_text', 'correct_version', 'unobstructed'}


def catalogue():
    return read_json(ROOT / 'presets/ugc_story.json')


def local_path(path):
    target = Path(path).resolve()
    if not target.is_relative_to(ROOT.parent):
        raise ValueError('UGC paths must stay inside this workspace')
    return target


def images_only(value):
    """Also scan nested/expanded params, not just the visible media dictionary."""
    if isinstance(value, dict):
        for key, child in value.items():
            key = key.lower().replace('-', '_')
            if (re.search(r'(audio|video|motion|voice|music|performance).*(ref|input|file|element)', key)
                    or key in {'source_video', 'source_audio', 'lip_sync_audio'}):
                raise ValueError('lesson 8 image-only inputs: forbidden ' + key)
            images_only(child)
    elif isinstance(value, list):
        for child in value:
            images_only(child)
    elif isinstance(value, str) and re.search(r'@(?:image|element|video|audio)\w*|<<<\s*element', value, re.I):
        raise ValueError('unassigned/fictitious asset tag; use neutral roles')


def validate_existing(value):
    """Typed Q7: unknown fields and non-image file descriptions fail closed."""
    if value == 'missing':
        return value
    if not isinstance(value, dict) or set(value) - {'manifest', 'files'} or not value:
        raise ValueError('references must be missing or a typed image manifest/files object')
    if 'manifest' in value:
        if not isinstance(value['manifest'], str) or local_path(value['manifest']).suffix.lower() != '.json':
            raise ValueError('local JSON image manifest required')
    if 'files' in value:
        if not isinstance(value['files'], list) or not value['files']:
            raise ValueError('nonempty image files required')
        for row in value['files']:
            if (not isinstance(row, dict) or set(row) != {'type', 'path', 'role'} or row['type'] != 'image'
                    or row['role'] not in catalogue()['role_priority']
                    or local_path(row['path']).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.webp')):
                raise ValueError('only typed local image references are accepted')
    return value


def inspect_manifest(path):
    """Decode real images AND require a separate content inspection bound to bytes.

    The human observations are evidence inputs, never conclusions inferred from a
    PNG decoder. Part B writes this same contract after actual image inspection.
    """
    path = local_path(path)
    manifest = read_json(path)
    if not isinstance(manifest, dict) or manifest.get('version') != 1 or not manifest.get('assets'):
        raise ValueError('version=1 reference manifest with real assets required')
    images_only(manifest)
    if manifest.get('reference_plan'):
        from ugc_images import fresh_assets
        fresh = fresh_assets(manifest['reference_plan'], manifest['reference_assets'])
        if set(fresh) != {n['id'] for n in manifest['reference_plan']['nodes']}:
            raise ValueError('reference dependencies or approval changed; regenerate manifest')
        for a in manifest['assets']:
            if a['id'] not in fresh or a['sha256'] != fresh[a['id']]['sha256'] or a['approval'] != fresh[a['id']]['approval']:
                raise ValueError('manifest differs from approved reference graph')
    roles = catalogue()['role_priority']
    seen, result = set(), []
    for source in manifest['assets']:
        row = deepcopy(source)
        if not row.get('id') or row['id'] in seen or row.get('role') not in roles:
            raise ValueError('unique reference ID and an explicit known role required')
        seen.add(row['id'])
        file = local_path(path.parent / row['file'])
        if not file.is_file() or sha(file) != row.get('sha256'):
            raise ValueError('reference file missing or SHA changed: ' + row['id'])
        from video_prompts import validate_media
        if not validate_media(str(file), 'Image'):
            raise ValueError('reference is not a decodable image')
        if (not isinstance(row.get('parts'), list) or not row['parts'] or
                any(x != '*' and (type(x) is not int or x < 1) for x in row['parts'])):
            raise ValueError('reference applicable parts required')
        if not row.get('subject') or not row.get('controls') or not isinstance(row['controls'], dict):
            raise ValueError('subject and observable controls required')
        if not row.get('preserve') or not isinstance(row.get('ignore'), list) or set(row['preserve']) - set(row['controls']):
            raise ValueError('reference preserve/ignore map required')
        decision = row.get('approval') or {}
        if (decision.get('reviewer') not in ('max', 'human') or decision.get('verdict') != 'approved'
                or decision.get('sha256') != row['sha256'] or not decision.get('evidence')):
            raise ValueError('current human SHA approval required; approved:true is insufficient')
        origin = row.get('origin') or {}
        if not origin.get('source', '').startswith('own:') or not origin.get('evidence'):
            raise ValueError('own reference provenance and rights evidence required')
        if origin.get('real_person') and not origin.get('permission_evidence'):
            raise ValueError('real person requires permission evidence')
        qa_path = local_path(path.parent / row['qa_file'])
        if not qa_path.is_file() or sha(qa_path) != row.get('qa_sha256'):
            raise ValueError('reference QA artifact missing or changed')
        qa = read_json(qa_path)
        if (qa.get('sha256') != row['sha256'] or qa.get('reviewer') not in ('human', 'max')
                or not qa.get('evidence') or not qa.get('observations') or qa.get('status') != 'pass'
                or any(qa.get('checks', {}).get(key) is not True for key in CHECKS)
                or qa.get('unresolved_details')):
            raise ValueError('content QA incomplete, occluded details or stale SHA: ' + row['id'])
        if row['role'] == 'START FRAME' and qa.get('checks', {}).get('phone_ugc') is not True:
            raise ValueError('start frame requires human phone-UGC inspection')
        if row['role'] == 'UI' and (not qa.get('exact_text') or qa.get('checks', {}).get('exact_ui') is not True):
            raise ValueError('UI requires exact text/state inspection')
        if row['role']=='CHARACTER BOARD':
            from ugc_images import qa_asset
            from imagecheck import read_dimensions, ratio_of
            ratio=ratio_of(*read_dimensions(file))
            if ratio not in ('3:2','16:9') or not qa.get('panels'):
                raise ValueError('character board requires six real landscape panels')
            checked=qa_asset(dict(role='CHARACTER BOARD',ratio=ratio),file,dict(sha256=row['sha256'],facts=qa.get('facts',{})),
                             reader=lambda _:qa.get('ocr_lines'),panels=qa['panels'])
            if checked['status']!='pass': raise ValueError('board pixel/enum/OCR QA failed')
        from refs import check_file_identity
        declaration = dict(source=origin['source'], roles_by='human', allowed_roles=['identity'])
        # SHA provenance always wins, including a lesson picture renamed as own.
        check_file_identity(file, declaration=declaration)
        row.update(file=str(file), qa=qa, declaration=declaration)
        result.append(row)
    return dict(path=str(path), sha256=sha(path), assets=result)


def resolve_controls(assets):
    priority = catalogue()['role_priority']
    resolved = {}
    for row in sorted(assets, key=lambda x: priority[x['role']]):
        for feature in row['preserve']:
            key = row['subject'] + ':' + feature
            old = resolved.get(key)
            value = row['controls'][feature]
            if old and old['priority'] == priority[row['role']] and old['value'] != value:
                raise ValueError('equal-priority reference conflict: ' + key)
            if not old:
                resolved[key] = dict(value=value, asset=row['id'], priority=priority[row['role']])
    return resolved


def select(manifest, part, model, ratio):
    """Canonical masters and direct attachments are deliberately distinct."""
    data = inspect_manifest(manifest)
    number = part['number']
    applicable = [deepcopy(a) for a in data['assets'] if '*' in a['parts'] or number in a['parts']]
    raw = read_json(local_path(manifest))
    choice = raw.get('clips', {}).get(str(number)) or {}
    # A compiled look overrides the base clothes only in its assigned parts.
    # Manual manifests keep their explicit preserve/ignore interpretation.
    look = raw.get('reference_plan', {}).get('assignments', {}).get(str(number), {}).get('look')
    outfit = next((a for a in applicable if a['id']==look and a['role']=='WARDROBE'), None)
    if outfit:
        for a in applicable:
            if a['role'].startswith('CHARACTER') and a['subject']==outfit['subject'] and 'wardrobe' in a['preserve']:
                a['preserve'].remove('wardrobe')
                a['ignore']=list(dict.fromkeys(a['ignore']+['wardrobe']))
    controls = resolve_controls(applicable)
    character = next((a for role in ('CHARACTER FACE', 'CHARACTER', 'CHARACTER BOARD', 'CHARACTER BODY')
                      for a in applicable if a['role'] == role and (not choice.get('character') or a['id']==choice['character'])), None)
    ui = next((a for a in applicable if a['role'] == 'UI' and (not choice.get('ui') or a['id']==choice['ui'])), None)
    if not character or not ui:
        raise ValueError('each clip needs approved CHARACTER and UI masters')
    masters = [character, ui]
    raw = read_json(local_path(manifest))
    choice = raw.get('clips', {}).get(str(number))
    if not isinstance(choice, dict) or not isinstance(choice.get('start_frame'), dict):
        raise ValueError('explicit first-frame decision required for every clip')
    start = choice['start_frame']
    if not start.get('reason') or start.get('status') not in ('OMITTED', 'APPROVED IMAGE'):
        raise ValueError('first frame must be OMITTED or APPROVED IMAGE with a reason')
    frame = None
    if start['status'] == 'OMITTED':
        if start.get('asset'):
            raise ValueError('OMITTED first frame cannot name an image')
        if model == 'kling3_0':
            raise ValueError('standard Kling identity requires an approved I2V first frame; choose Omni or Seedance')
    else:
        frame = next((a for a in applicable if a['id'] == start.get('asset') and a['role'] == 'START FRAME'), None)
        if not frame:
            raise ValueError('approved first-frame file not bound')
        if any(frame.get('derived_from',{}).get(a['id'])!=a['sha256'] for a in masters):
            raise ValueError('first frame must bind both canonical master SHAs')
        from imagecheck import read_dimensions
        width, height = read_dimensions(frame['file'])
        rw, rh = map(int, ratio.split(':'))
        if abs(width/height - rw/rh) > 0.02:
            raise ValueError('I2V ratio must match the actual first-frame image')
    ids = choice.get('references', [a['id'] for a in masters])
    if not isinstance(ids, list) or len(set(ids)) != len(ids):
        raise ValueError('unique direct reference list required')
    direct = []
    for aid in ids:
        a = next((a for a in applicable if a['id'] == aid), None)
        if a is None or a['role'] in ('INSPIRATION', 'START FRAME'):
            raise ValueError('inapplicable reference; start frame has its own field')
        direct.append(a)
    if not {a['id'] for a in masters} <= set(ids):
        raise ValueError('direct set must contain the selected character and UI masters')
    if frame:
        # Seedance: the approved frame already carries the face and the screen. start_image alone has run live;
        # the mix with image_references has not, and the lesson asks for the smallest approved subset (02.11.2026).
        direct = [frame] if model == 'seedance_2_0' else [frame, *direct]
    if len(direct) > 2 and not choice.get('extra_reason'):
        raise ValueError('more than two references needs a material reason')
    if model == 'kling_o3_image_reference' and len(direct) > 4:
        raise ValueError('Omni builder maximum is four references, not API maximum seven')
    if model == 'kling3_0':
        # HF standard does not expose Elements: only the composed approved frame.
        if len(ids) != 2:
            raise ValueError('standard HF Kling cannot bind extra identity Elements')
        direct = [frame]
    used = {a['id'] for a in direct}
    input_map = []
    for i, a in enumerate(direct, 1):
        preserve = [f for f in a['preserve'] if controls[a['subject']+':'+f]['asset'] == a['id']]
        ignored = list(dict.fromkeys(a['ignore'] + [f for f in a['preserve'] if f not in preserve]))
        input_map.append(dict(alias='Image'+str(i), asset=a['id'], role=a['role'], file=a['file'], sha256=a['sha256'],
                              preserve=preserve, ignore=ignored, source=a['origin'], approval=a['approval'],
                              qa_sha256=a['qa_sha256'], declaration=a['declaration']))
    return dict(manifest_path=data['path'], manifest_sha256=data['sha256'], masters=[a['id'] for a in masters],
                direct=input_map, first_frame=deepcopy(start), controls=controls,
                extra_reason=choice.get('extra_reason'),
                ratio_control='inherited from first frame' if frame else 'captured aspect_ratio setting',
                preview_reason='Omni snapshot has no start_image / exact-first-frame role' if frame and model == 'kling_o3_image_reference' else None)


def declaration_for(contract, path):
    data = inspect_manifest(contract['manifest_path'])
    if data['sha256'] != contract['manifest_sha256']:
        raise ValueError('reference manifest/approval changed; repackage and review')
    return next((a['declaration'] for a in data['assets'] if a['file'] == str(Path(path).resolve())), None)


def require_character_mode(refs, mode):
    """Part B supplies the board and lineage when the actual story is Extended."""
    if mode != 'EXTENDED':
        return refs['masters']
    assets = inspect_manifest(refs['manifest_path'])['assets']
    character = next(a for a in assets if a['id'] == refs['masters'][0])
    board = next((a for a in assets if a['role'] == 'CHARACTER BOARD' and a['subject'] == character['subject']), None)
    if not board or board['qa'].get('checks', {}).get('six_consistent_views') is not True:
        raise ValueError('Extended story requires the approved board with six-view human QA from part B')
    anchors=[a for a in assets if a['subject']==character['subject'] and a['role'] in ('CHARACTER FACE','CHARACTER BODY')]
    if not any(a['role']=='CHARACTER FACE' for a in anchors):
        raise ValueError('Extended story needs a clean face cropped from the approved board')
    from ugc_pixels import crop_bytes
    for anchor in anchors:
        lineage=anchor.get('lineage') or {}
        panel=lineage.get('panel'); box=board['qa'].get('panels',{}).get(panel)
        if (anchor.get('derived_from')!={board['id']:board['sha256']} or lineage.get('board_sha256')!=board['sha256']
                or not box or lineage.get('box')!=box or anchor['file']==board['file']
                or local_path(anchor['file']).read_bytes()!=crop_bytes(board['file'],box)):
            raise ValueError('clean anchor must be an exact panel crop with board SHA and coordinates')
        if anchor['role']=='CHARACTER FACE' and panel!='neutral_face': raise ValueError('face must use the neutral frontal panel')
        if anchor['role']=='CHARACTER BODY' and panel not in ('front_body','three_quarter'): raise ValueError('body must use its body panel')
    return list(dict.fromkeys([board['id'], *refs['masters']]))
