"""Image-first UGC stories (lesson 8A): offline interview, cards and production packs."""
from copy import deepcopy
import json
from pathlib import Path
import re
import sys

from core import read_json, write_json
from lesson_models import digest
from ugc_refs import catalogue, images_only, local_path
from ugc_timing import split_speech


def concepts(audience):
    p = catalogue()
    situation = p['situations'].get(audience.get('situation'))
    if not situation or audience.get('angle') not in situation['angles']:
        raise ValueError('select an observable situation and a compatible dossier angle; age label is not a situation')
    from prompt_builder import load_presets
    bank = load_presets()
    persona = audience.get('persona', situation['persona'])
    if persona not in bank['personas'] or persona.startswith('care_'):
        raise ValueError('one known demonstrator persona required')
    if audience.get('attributes') or audience.get('diagnosis'):
        raise ValueError('sensitive viewer attributes are not a staging brief')
    rows = [dict(deepcopy(row), context=situation['context'], situation_action=situation['action'],
                 persona=persona, look=bank['personas'][persona]['look'], setting=bank['personas'][persona]['setting'],
                 angle=audience['angle'], source='presets/angles.json + personas.json; dossier staging') for row in p['concepts']]
    if not 2 <= len(rows) <= 3 or len({(r['scene'], r['action']) for r in rows}) != len(rows):
        raise ValueError('concept choices must be visibly different scenes/actions')
    return rows


def interview(state=None, answers=None):
    state = deepcopy(state or {'version': 1, 'answers': {}})
    if set(answers or {}) - set(catalogue()['questions']):
        raise ValueError('answers must use Q1–Q8 field names')
    state['answers'].update(deepcopy(answers or {}))
    missing = next((k for k in catalogue()['questions'] if k not in state['answers']), None)
    question = None if missing is None else dict(field=missing, text=catalogue()['questions'][missing])
    if missing == 'concept':
        question['choices'] = concepts(state['answers']['audience'])
    return dict(state, question=question, complete=missing is None)


def product_contract(product):
    import diagnostic_quiz as Q
    if (product.get('name') != 'PersProtect' or product.get('type') != 'web_service'
            or product.get('story_status') != 'synthetic_demonstrator' or not product.get('basis')):
        raise ValueError('PersProtect web service and synthetic demonstrator with internal basis required')
    if product.get('testimonial') or product.get('customer_history') or product.get('results'):
        raise ValueError('synthetic demonstrator cannot inherit a customer experience')
    first = Q.first_screen(product.get('funnel'))
    if first is None:
        raise ValueError('actual first screen is unknown; never substitute the first question')
    if product.get('promise') != first['text']:
        raise ValueError('promise must match the selected funnel actual first screen')
    from copy_bank import fragments
    if product.get('benefit') not in fragments():
        raise ValueError('free product description does not approve claims')
    validate_honesty(product['benefit'])
    snapshot = Q.snapshot()
    return dict(name='PersProtect', type='web_service', mode='SCREEN / UI ANCHOR', benefit=product['benefit'],
                story_status='synthetic_demonstrator', basis=product['basis'], visible_disclosure='',
                funnel=product['funnel'], promise=first['text'], first_screen=first,
                captured_at=snapshot['captured_at'], snapshot_sha256=Q.content_digest(snapshot),
                source_js_sha256=snapshot['js_sha256'], first_screen_sha256=digest(first))


def validate_honesty(text):
    # Closed bank + exact approvals are the primary allow-list; these are extra
    # refusals for bank stories which describe a customer's invented experience.
    if re.search(r"\b(?:I|my|mine|me|testimonial|review|guarantee\w*|money.back|certified|million|billion)\b|\d\s*%|\b(?:я|мой|мне|отзыв\w*|гарант\w*)\b", text, re.I):
        raise ValueError('synthetic demonstrator: no invented experience, testimonial, statistics or guarantee')
    if re.search(r"\b(?:we(?:['’]ve| have)?\s+(?:tried|used|love\w*|bought|saved|lost|earned)|our\s+(?:family|household|experience|results)|нас|наш\w*|мы)\b", text, re.I):
        raise ValueError('synthetic demonstrator cannot claim collective customer experience')


def validate_speech(speech, approval=None):
    from copy_bank import fragments, approved_fragments
    from lint import lint_item, authority_findings
    from prompt_builder import load_presets
    p = load_presets()
    bank = fragments(p)
    approved = approved_fragments(approval)
    role_fields = {'hook': 'hook', 'body': 'story', 'cta': 'cta'}
    copy = {}
    for row in speech.get('segments', []):
        if row.get('role') not in role_fields or not isinstance(row.get('text'), str) or not row['text'].strip():
            raise ValueError('speech requires exact text and hook/body/cta roles')
        text, role = row['text'].strip(), row['role']
        field = role_fields[role]
        origins = bank.get(text, [])
        if text not in bank and text not in approved:
            raise ValueError('speech is neither bank-authored nor exactly Max-approved')
        if text in approved:
            approved_copy = approval['copy']
            values = approved_copy.get(field, []) if isinstance(approved_copy, dict) else []
            if text not in (values if isinstance(values, list) else [values]):
                raise ValueError('approved copy must retain its hook/story/cta role')
        elif role == 'hook' and not any(o.startswith('hooks.json:') for o in origins):
            raise ValueError('hook must come from the hook bank')
        elif role == 'cta' and not any(':cta' in o or ':ma_cta' in o for o in origins):
            raise ValueError('CTA must come from the CTA bank')
        elif role == 'body' and all(o.startswith('hooks.json:') or ':cta' in o for o in origins):
            raise ValueError('bank line cannot be reassigned to another role')
        if role != 'cta' and re.search(r'\bfree\b|no cost|бесплат', text, re.I):
            raise ValueError('free is allowed only in CTA')
        validate_honesty(text)
        copy.setdefault(field, []).append(text)
        issues = lint_item({field: text}, {}, p['guardrails']) + authority_findings({field: text})
        if any(i['level'] == 'block' for i in issues):
            raise ValueError('script blocked by dossier lint: ' + ', '.join(i['rule'] for i in issues if i['level'] == 'block'))
    if not copy:
        raise ValueError('approved exact speech required')
    validate_whole_speech(speech)
    return copy


def validate_whole_speech(speech):
    from lint import lint_item, authority_findings
    from prompt_builder import load_presets
    # Role checks alone miss claims made by combining otherwise allowed lines.
    whole = ''.join(r['text'] for r in speech['segments'])
    validate_honesty(whole)
    issues = lint_item({'story': whole}, {}, load_presets()['guardrails']) + authority_findings({'story': whole})
    if any(i['level'] == 'block' for i in issues):
        raise ValueError('complete script blocked by dossier lint: ' + ', '.join(i['rule'] for i in issues if i['level'] == 'block'))
    return whole


def reference_plan(parts, scale):
    allowed = {'locations', 'angles', 'actions', 'outfits', 'recurring', 'full_body', 'profile_or_back'}
    if set(scale) - allowed:
        raise ValueError('unknown story-scale field; file count is not story scale')
    for key in ('locations', 'angles', 'actions', 'outfits'):
        if type(scale.get(key, 1)) is not int or scale.get(key, 1) < 1:
            raise ValueError('positive story-scale counts required')
    reasons = []
    if len(parts) >= 3:
        reasons.append('three or more script parts')
    for key in ('locations', 'angles', 'actions', 'outfits'):
        if scale.get(key, 1) > (2 if key in ('angles', 'actions') else 1):
            reasons.append('multiple ' + key)
    reasons += [key for key in ('recurring', 'full_body', 'profile_or_back') if scale.get(key)]
    return dict(character_mode='EXTENDED' if reasons else 'QUICK',
                reason=', '.join(reasons) if reasons else 'one or two simple parts, one location/outfit, limited angles',
                product_mode='SCREEN / UI ANCHOR', masters=['CHARACTER', 'UI'], default_direct_count=2,
                start_frame='per-clip decision; standard Kling I2V requires an approved frame',
                generation_owner='part B', approvals='human, bound to SHA; never autonomous')


def model_contract(models):
    from ugc_refs import ROOT
    kling = read_json(ROOT / 'presets/video/kling-facts-2026-10-19.json')
    seedance = read_json(ROOT / 'HIGGSFIELD-FACTS-2026-10-08.json')['SD_seedance_2_0']
    if not isinstance(models, list) or not 1 <= len(models) <= 2:
        raise ValueError('choose one model or one Kling plus Seedance')
    result = []
    for entry in models:
        if set(entry) - {'model', 'surface', 'ratio', 'duration', 'shots'}:
            raise ValueError('unconfirmed model parameter; do not transfer fal settings to Higgsfield')
        model = entry.get('model')
        if model not in ('kling3_0', 'kling_o3_image_reference', 'seedance_2_0'):
            raise ValueError('lesson 8 requires Kling 3 / Omni or Seedance 2.0; voice-video is a different route')
        ratio = entry.get('ratio', '9:16')
        if ratio not in (seedance if model == 'seedance_2_0' else kling[model])['aspect_ratios'] or ratio == 'auto':
            raise ValueError('ratio not supported by captured surface')
        limit = 15 if model == 'seedance_2_0' else 10
        requested = entry.get('duration')
        if requested is not None and (type(requested) is not int or not (4 if limit == 15 else 3) <= requested <= limit):
            raise ValueError('builder duration outside model limits')
        shots = entry.get('shots', 'single')
        if shots not in ('single', 'custom'):
            raise ValueError('unknown shots mode')
        reason = None
        if entry.get('surface') != 'higgsfield':
            reason = 'surface schema not captured locally; preview only, no provider request'
        if shots == 'custom':
            reason = 'custom prompt/multi_prompt binding not captured; separate clips are available'
        result.append(dict(model=model, surface=entry.get('surface'), ratio=ratio, duration=requested, shots=shots, preview_reason=reason))
    if len({r['model'] for r in result}) != len(result) or (len(result) == 2 and 'seedance_2_0' not in {r['model'] for r in result}):
        raise ValueError('two-model story must use one Kling and Seedance')
    if len({r['ratio'] for r in result}) != 1:
        raise ValueError('shared story needs one aspect ratio')
    return result


def visual_parts(parts, concept, recording):
    p = catalogue()
    structure = recording.get('structure', 'continuous')
    if structure not in p['structures']:
        raise ValueError('unknown UGC recording structure')
    if recording.get('broll', False) not in (False, True):
        raise ValueError('B-roll must be explicitly true/false')
    if set(recording) - {'structure', 'camera', 'broll', 'beats'}:
        raise ValueError('unknown recording direction; use a reviewed finite staging choice')
    camera = recording.get('camera', concept['camera'])
    if camera not in p['camera']:
        raise ValueError('one known camera treatment per shot required')
    beats = p['beats']
    if structure != 'continuous':
        selectors = recording.get('beats', [b['id'] for b in beats[:len(parts)]])
        if len(selectors) != len(parts) or len(set(selectors)) != len(selectors):
            raise ValueError('each montage part needs a distinct informative beat; choose a shorter story or continuous take')
        beats = [next((b for b in beats if b['id'] == selector), None) for selector in selectors]
        if any(b is None for b in beats):
            raise ValueError('unknown montage beat')
    seen = set()
    for index, part in enumerate(parts):
        if concept.get('voiceover_only') and part['delivery'] != 'VOICEOVER':
            raise ValueError('interface inserts require VOICEOVER; visible lip-sync cannot be cut away')
        insert = structure == 'hook_inserts' and index > 0 and index < len(parts)-1
        if insert and part['delivery'] != 'VOICEOVER':
            raise ValueError('hook detail inserts require VOICEOVER')
        information = (part['role'], part['text'].strip())
        if structure != 'continuous' and information in seen:
            raise ValueError('each montage shot must add new information')
        seen.add(information)
        part['visual'] = dict(action=concept['action'], camera=camera,
                              framing='over-shoulder interface insert' if insert else concept['framing'],
                              information=concept['information'] + ': ' + part['role'],
                              bridge='same phone orientation and hand position',
                              transition='continuous hold' if structure == 'continuous' else 'hard cut after the complete phrase',
                              opening=f"{concept['context']} in {concept['setting']}; {concept['framing']}; seated demonstrator, phone on the table, available light, ordinary phone capture",
                              end_state='Hands rest beside the phone; preserve the approved screen and wardrobe.',
                              lips=part['mouth'])
        if structure != 'continuous':
            part['visual'].update({k: beats[index][k] for k in ('action', 'information', 'end_state')})
            part['visual']['beat_id']=beats[index]['id']
        if index:
            part['visual']['opening'] += '; continuation state: ' + parts[index-1]['visual']['end_state']
    from ugc_continuity import progress
    return progress(parts)


def build_story(brief):
    images_only(brief)
    from ugc_refs import validate_existing
    validate_existing(brief.get('references'))
    state = interview(answers=brief)
    if not state['complete']:
        raise ValueError('incomplete brief: ' + state['question']['field'])
    b = deepcopy(brief)
    product = product_contract(b['product'])
    choices = concepts(b['audience'])
    concept = choices[0] if b['concept'] == 'decide' else next((x for x in choices if x['id'] == b['concept']), None)
    if concept is None:
        raise ValueError('select one of the grounded visible concepts')
    models = model_contract(b['models'])
    speech = b['speech']
    copy = validate_speech(speech, speech.get('copy_approval'))
    language = speech.get('language')
    if language not in catalogue()['language_names']:
        raise ValueError('explicit supported language label required; never translate silently')
    if language not in ('en', 'es', 'ja', 'ko', 'zh') and any(m['model'].startswith('kling') for m in models):
        risk = speech.get('language_risk') or {}
        if risk.get('reviewer') != 'max' or not risk.get('evidence') or risk.get('accepted') is not True:
            raise ValueError('unsupported Kling dialogue language requires explicit Max risk acceptance or approved adaptation')
    if speech.get('vocalization_seconds', 0) and speech.get('vocalization') not in ('sigh', 'laugh'):
        raise ValueError('timed pre-line vocalization must be explicit')
    names = [m['model'] for m in models]
    parts = split_speech(speech, names)
    scale = {} if b['scale'] == 'decide' else b['scale']
    recording = {'structure': 'continuous'} if b['recording'] == 'decide' else b['recording']
    parts = visual_parts(parts, concept, recording)
    for part in parts:
        for m in models:
            timing = part['timings']['seedance' if m['model'] == 'seedance_2_0' else 'kling']
            if m['duration'] is not None and m['duration'] != timing['duration']:
                raise ValueError('requested duration differs from speech budget; choose derived duration or re-split')
    card = dict(version=1, route='ugc-story', brief=b, product=product, concept=concept, models=models, copy=copy,
                speech=deepcopy(speech), parts=parts, recording=recording, reference_plan=reference_plan(parts, scale),
                status='awaiting_references', script_review='required for the new story', automatic_spend=False)
    card['sha256'] = digest(card)
    return card


def verify_card(card):
    if build_story(card.get('brief', {})) != card:
        raise ValueError('UGC card no longer matches its brief, bank or quiz snapshot; rebuild')
    return card


def package(card, manifest, out, state, reviews=None):
    """Write independent, reviewable lesson-adapter plans. No quote or send here."""
    from core import state_lock
    verify_card(card)
    with state_lock(package_family(card, out)):
        return _package(card, manifest, out, state, reviews)


def package_family(card, out):
    # Keep revision links when speech, scale or model settings change. A separate
    # output root separates intentionally independent productions.
    identity=dict(product=card['product']['name'],funnel=card['product']['funnel'],
                  audience=card['brief']['audience'],concept=card['concept']['id'])
    return local_path(out)/('UGC-FAMILY-'+digest(identity)[:16])


def _package(card, manifest, out, state, reviews=None):
    from ugc_prompts import packages
    from lesson_models import plan
    local_path(out)
    local_path(state)
    rows = packages(verify_card(card), manifest)
    destination = local_path(out) / ('UGC-' + card['sha256'][:12])
    index_path = package_family(card, out) / 'package-index.json'
    index = read_json(index_path, {'requests': {}, 'history': []})
    result = dict(version=1, card=card, card_sha256=card['sha256'], manifest=str(local_path(manifest)),
                  clips=[], status='quote_required', automatic_spend=False)
    for row in rows:
        row = deepcopy(row)
        if reviews and row['id'] in reviews:
            row['request']['request_review'] = reviews[row['id']]
        if row['preview_reason']:
            row['status'] = 'preview_only'
        else:
            key = digest({k: v for k, v in row['request'].items() if k != 'request_review'})
            previous = index['requests'].get(key)
            from ugc_package_cache import reuse, unresolved
            if previous:
                planned = reuse(local_path(previous['batch']), row['request'])
            else:
                for older in index['requests'].values():
                    if older['id'] == row['id'] and unresolved(local_path(older['batch'])):
                        raise ValueError('previous revision has an unknown outcome; inspect it before a new package')
                planned = plan(row['request'], local_path(out), local_path(state))
                index['requests'][key] = dict(id=row['id'], batch=planned['path'], previous_batches=[v['batch'] for v in index['requests'].values() if v['id']==row['id']])
                # Persist each plan immediately: a crash must not lose its send identity.
                write_json(index_path, index)
            row.update(batch=planned['path'], request_preview=planned['request_review_preview'], status=planned['planning_status'],
                       request_plan_sha256=planned['items'][0]['request_plan_sha256'], request_sha256=planned['request_sha256'])
            row['previous_batches']=index['requests'][key].get('previous_batches',[])
        result['clips'].append(row)
    result['sha256'] = digest(result)
    revision = destination / ('production-' + result['sha256'] + '.json')
    if not revision.exists():
        write_json(revision, result)
    if str(revision) not in index['history']:
        index['history'].append(str(revision))
    write_json(index_path, index)
    write_json(destination / 'production.json', result)
    return dict(result, path=str(destination / 'production.json'))


def validate_item(item, payload=None):
    from ugc_prompts import packages
    from ugc_refs import inspect_manifest
    contract = item.get('ugc_contract')
    if not contract:
        raise ValueError('UGC request requires its complete story contract')
    images_only(item.get('params', {}))
    images_only(item.get('media', {}))
    images_only(payload or {})
    if inspect_manifest(contract['manifest_path'])['sha256'] != contract['manifest_sha256']:
        raise ValueError('reference manifest/QA/approval changed; repackage and review')
    verify_card(contract['card'])
    rows = packages(contract['card'], contract['manifest_path'])
    row = next((r for r in rows if r['id'] == contract['clip_id']), None)
    if row is None or row['preview_reason'] or row['request']['ugc_contract'] != contract:
        raise ValueError('UGC package is absent, preview-only or changed')
    expected = row['request']
    for key in ('model', 'prompt', 'params', 'media', 'copy', 'copy_approval', 'ratio', 'reference_roles', 'recipe'):
        if item.get(key) != expected.get(key):
            raise ValueError('UGC actual request differs from production package: ' + key)
    if payload is not None:
        wire = dict(expected['params'], prompt=expected['prompt'], **expected['media'])
        if payload != wire:
            raise ValueError('UGC wire differs from its exact production package')
    return row


def cmd(args):
    try:
        if args.action == 'interview':
            path = local_path(args.file)
            state = read_json(path, None)
            answers = read_json(local_path(args.answers)) if args.answers else {}
            result = interview(state, answers)
            write_json(path, result)
        elif args.action == 'plan':
            result = build_story(read_json(local_path(args.brief)))
            path = local_path(args.out) / ('UGC-' + result['sha256'][:12]) / 'story-card.json'
            write_json(path, result)
            result = dict(result, path=str(path))
        elif args.action == 'package':
            result = package(read_json(local_path(args.file)), local_path(args.manifest), args.out, args.state,
                             read_json(local_path(args.reviews)) if args.reviews else None)
        elif args.action == 'assemble':
            from ugc_assemble import assemble
            result = assemble(read_json(local_path(args.file)), read_json(local_path(args.clips)), args.model, local_path(args.out), render=args.render)
        elif args.action == 'video-qa':
            from ugc_assemble import check_clip
            pack = read_json(local_path(args.file))
            results = []
            for clip in read_json(local_path(args.clips)):
                row = next((r for r in pack['clips'] if r['id'] == clip['id']), None)
                if row is None:
                    raise ValueError('unknown clip ID')
                results.append(check_clip(row, clip))
            result = dict(clips=results, production_approved=False)
        else:
            from ugc_commands import run
            result = run(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    parser = sp.add_parser('ugc-story', help='lesson 8 image-only UGC stories; offline planning, no spend')
    sub = parser.add_subparsers(dest='action', required=True)
    from ugc_commands import register as register_more
    register_more(sub, common, cmd)
    for action in ('interview', 'plan', 'package', 'assemble', 'video-qa'):
        p = sub.add_parser(action, help='UGC story ' + action)
        common(p)
        p.set_defaults(fn=cmd)
        if action == 'plan':
            p.add_argument('--brief', required=True, help='complete Q1–Q8 JSON brief; no repeated interview')
        else:
            p.add_argument('--file', required=True, help='session JSON / story-card.json / production.json')
        if action == 'interview':
            p.add_argument('--answers', help='JSON containing any Q1–Q8 answers, including answers ahead')
        if action == 'package':
            p.add_argument('--manifest', required=True, help='approved image manifest v1 with SHA and content QA artifacts')
            p.add_argument('--reviews', help='clip ID to exact request-preview review from Max; never amount consent')
        if action in ('assemble', 'video-qa'):
            p.add_argument('--clips', required=True, help='ordered clip paths, SHA, duration and human speech/visual QA')
        if action == 'assemble':
            p.add_argument('--model', required=True, help='select one model branch of the production pack')
            p.add_argument('--render', action='store_true', help='local deterministic render with existing vif_edit (requires ffmpeg)')
