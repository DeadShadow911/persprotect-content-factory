"""B-roll-only reference graph and model label adapter. L8 remains image-only."""
from copy import deepcopy
import math
import re

from broll import ROOT, local
from broll_plan import verify
from core import read_json, write_json, state_lock
from provider_request import digest, file_sha

ROLES = {'identity', 'product geometry', 'wardrobe', 'location', 'composition/keyframe', 'motion/performance',
         'camera movement', 'edit source', 'continuation source', 'voice timbre', 'dialogue timing', 'ambience/foley', 'music rhythm/style', 'storyboard'}
FACTS = {'anatomy': 'correct', 'contact': 'plausible', 'continuity': 'consistent', 'screen': 'unreadable',
         'free_zone': 'clear', 'lips': 'closed', 'logos': 'absent'}


def bindings(refs, model, mode, labels=None):
    labels = labels or {}
    counts = dict(image=0, video=0, audio=0)
    seen = set()
    result = []
    fields = {}
    for row in refs:
        r = deepcopy(row)
        kind = r.get('kind')
        if kind not in counts or not re.fullmatch(r'REF-(IMG|VID|AUD)-\d{2}', r.get('id', '')) or r['id'] in seen:
            raise ValueError('reference ID missing/duplicate or unknown type')
        if r['id'].split('-')[1] != {'image':'IMG','video':'VID','audio':'AUD'}[kind]:
            raise ValueError('reference ID/type mismatch')
        field = r.get('field') or {'image':'image_references','video':'video_references','audio':'audio_references'}[kind]
        if field not in {'image':('start_image','end_image','image_references'),'video':('video_references',),'audio':('audio_references',)}[kind]:
            raise ValueError('reference file type and API role differ')
        fields[field] = fields.get(field,0)+1
        if field in ('start_image','end_image') and fields[field] != 1:
            raise ValueError('only one start/end frame is allowed')
        seen.add(r['id'])
        if r.get('role') not in ROLES or any(not r.get(k) for k in ('preserve', 'ignore', 'reason', 'shots')):
            raise ValueError('one primary reference role, preserve/ignore and necessity required')
        if not isinstance(r['preserve'], list) or not isinstance(r['ignore'], list):
            raise ValueError('reference inheritance must be explicit lists')
        file = local(r['file'])
        if file_sha(file) != r['sha256']:
            raise ValueError('reference SHA changed')
        if kind in ('video', 'audio'):
            from anim_qa import probe
            info = probe(file)
            duration = float(info.get('format', {}).get('duration', 0))
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError('reference duration unavailable')
            r['duration'] = duration
        counts[kind] += 1
        n = counts[kind]
        token = {'image':'Picture', 'video':'Video', 'audio':'Audio'}[kind]
        expected = f'<{token} {n}>' if model == 'minimax_h3' else f'Reference {kind.title()} {n}'
        if model == 'minimax_h3' and r['role'] in ('identity', 'product geometry') and mode == 'R2V':
            expected = f'<Subject {n}>'
        if model == 'seedance_2_0' and labels:
            expected = f'@{kind.title()} {n}'
            if labels.get(r['id']) != expected:
                raise ValueError('Seedance labels must match the supplied interface numbering')
        elif model.startswith('kling'):
            expected = {'start_image':'Start Frame', 'end_image':'End Frame'}.get(r.get('field')) or labels.get(r['id'])
            if not expected or '@' in expected:
                raise ValueError('Kling needs actual UI Element names, never invented @tags')
            if r.get('bound_voice') and r.get('voice_override') and not r.get('voice_change_approved'):
                raise ValueError('bound Element voice cannot be overridden silently')
        if 'label' in r and r['label'] != expected:
            raise ValueError('reference numbering changed')
        r.update(label=expected, file=str(file))
        result.append(r)
    if counts['audio'] and not counts['image'] and not counts['video']:
        raise ValueError('audio-only reference input is forbidden')
    if model in ('minimax_h3', 'seedance_2_0'):
        if counts['image'] > 9 or counts['video'] > 3 or counts['audio'] > 3 or sum(counts.values()) > 12:
            raise ValueError('reference ceiling: 9 images including start/end, 3 video, 3 audio, 12 total')
        if model == 'minimax_h3' and any(sum(r.get('duration',0) for r in result if r['kind']==kind)>15 for kind in ('video','audio')):
            raise ValueError('H3 reference video/audio duration must each total <=15 seconds')
    if model=='seedance_2_0':
        seedance_limits(fields,read_json(ROOT/'state-vif/schemas/seedance_2_0.json'))
    if model == 'kling3_0' and (counts['image'] > 2 or counts['video'] or counts['audio'] or any(r.get('field') not in ('start_image','end_image') for r in result)):
        raise ValueError('standard Kling supports only start/end image in this snapshot')
    if model == 'kling_o3_image_reference' and (counts['image'] > 7 or counts['video'] or counts['audio']):
        raise ValueError('Omni snapshot image ceiling is seven; no confirmed video/audio Elements')
    if len(set(labels)-seen):
        raise ValueError('unused interface label')
    return result


def seedance_limits(fields, schema):
    """Interpret only the captured count rules; stricter caps are honored, new rules fail closed."""
    names={p['name']:p for p in schema['params']}
    if set(fields)-set(names):
        raise ValueError('Seedance schema does not expose the requested reference field')
    for field,count in fields.items():
        if count>names[field].get('maxItems',12):
            raise ValueError('Seedance schema maxItems exceeded')
    image='size(params.image_references)+(params.start_image==null?0:1)+(params.end_image==null?0:1)'
    total='size(params.image_references)+size(params.video_references)+size(params.audio_references)+(params.start_image==null?0:1)+(params.end_image==null?0:1)'
    counts={image:sum(fields.get(k,0) for k in ('image_references','start_image','end_image')),
            total:sum(fields.values()),'size(params.video_references)':fields.get('video_references',0),
            'size(params.audio_references)':fields.get('audio_references',0)}
    known_other={
        'size(params.audio_references)==0||size(params.image_references)>0||size(params.video_references)>0||!(params.start_image==null)||!(params.end_image==null)',
        'params.mode!="fast"||!(params.resolutionin["1080p","4k"])'}
    for rule in schema.get('rules',[]):
        expression=re.sub(r'\s+','',rule['cel'])
        match=re.fullmatch(r'(.+)<=([0-9]+)',expression)
        if match and match[1] in counts:
            if counts[match[1]]>int(match[2]):
                raise ValueError('Seedance schema count rule exceeded')
        elif expression not in known_other:
            raise ValueError('new Seedance rule requires adapter review')
    if fields.get('audio_references') and not sum(fields.get(k,0) for k in ('image_references','video_references','start_image','end_image')):
        raise ValueError('Seedance audio-only input is forbidden')
    return True


def reference_plan(plan):
    verify(plan, allow_preview=True)
    from broll_prompts import compile_images
    images = compile_images(plan)
    nodes = []
    selected = {s['id'] for s in plan['shots']}
    for e in plan['continuity']['entities']:
        if not selected.intersection(e['shots']):
            continue
        if e['id'].startswith('PRODUCT') and plan['brief']['product']['type'] == 'web_service':
            continue  # a service is not an image of packaging
        nodes.append(dict(id=e['id']+'-ANCHOR', purpose='identity anchor', purpose_ru='Нейтральный якорь: '+e['id'],
                          prompt='A neutral photographic reference of '+e['descriptor']+'. Plain background, clear geometry, natural materials, clean unmarked surfaces.',
                          depends_on=[], ratio=plan['brief']['ratio'], needs_bible=False, exact_text=[],
                          reference_role={'CHAR':'identity','PRODUCT':'product geometry','PROP':'product geometry',
                                          'LOCATION':'location','WARDROBE':'wardrobe'}[e['id'].split('-')[0]]))
    anchors = {n['id']:n for n in nodes}
    for shot in images['shots']:
        anchor_ids = [e['id']+'-ANCHOR' for e in plan['continuity']['entities']
                      if shot['id'] in e['shots'] and e['id']+'-ANCHOR' in anchors]
        roles = ' '.join(f"Reference image {i+1} ({ident}) supplies {anchors[ident]['reference_role']} only."
                         for i,ident in enumerate(anchor_ids))
        nodes.append(dict(id=shot['id']+'-START', purpose='start frame', purpose_ru='Исходное состояние и композиция '+shot['id'],
                          prompt=shot['prompt']+' '+roles, depends_on=anchor_ids, ratio=plan['brief']['ratio'], needs_bible=True, exact_text=plan['brief']['visible_text']))
        if plan['brief']['mode'] == 'FL2V':
            nodes.append(dict(id=shot['id']+'-END', purpose='end frame', purpose_ru='Конечное состояние '+shot['id'],
                              prompt=shot['end_prompt']+' '+roles, depends_on=anchor_ids, ratio=plan['brief']['ratio'], needs_bible=True, exact_text=plan['brief']['visible_text']))
    result = dict(version=1, plan=deepcopy(plan), nodes=nodes, assets={}, bible_approval=None, bible_anchors=[], model='chatgpt_imagegen')
    result['graph_sha256'] = digest(dict(plan=plan, nodes=nodes))
    return result


def verify_graph(graph):
    verify(graph['plan'])
    rebuilt = reference_plan(graph['plan'])
    if graph['nodes'] != rebuilt['nodes'] or graph['graph_sha256'] != rebuilt['graph_sha256'] or graph['model'] != 'chatgpt_imagegen':
        raise ValueError('reference graph changed; regenerate and reapprove dependencies')
    return graph


def decision(d, sha):
    if d.get('reviewer') != 'max' or d.get('sha256') != sha or d.get('verdict') != 'approved' or not isinstance(d.get('evidence'),str) or not d['evidence'].strip():
        raise ValueError('Max decision with exact SHA and words is required; QA is not approval')
    return d


def _bible_sha(graph, assets, anchors):
    if not anchors or any(n not in assets for n in anchors):
        raise ValueError('approve the required neutral anchors before the continuity bible')
    return digest(dict(bible=graph['plan']['continuity'], anchors={n:assets[n]['sha256'] for n in anchors}))


def bible_sha(graph):
    assets = fresh(graph, require_all=False)
    anchors = [n['id'] for n in graph['nodes'] if not n['needs_bible'] and n['id'] in assets]
    return _bible_sha(graph, assets, anchors)


def confirm_bible(graph, d):
    verify_graph(graph)
    result = deepcopy(graph)
    result['bible_approval'] = decision(d, bible_sha(graph))
    result['bible_anchors'] = [n['id'] for n in graph['nodes'] if not n['needs_bible'] and n['id'] in graph['assets']]
    fresh(result, require_all=False)
    return result


def reference_qa(graph, node_id, image, observation, reader=None):
    verify_graph(graph)
    node = next(n for n in graph['nodes'] if n['id']==node_id)
    from ugc_pixels import decode
    from textcheck import ocr
    file = local(image)
    sha = file_sha(file)
    width, height, _ = decode(file)
    if set(observation) != {'sha256','facts'} or observation['sha256'] != sha or set(observation['facts']) != set(FACTS):
        raise ValueError('typed actual-image observations bound to SHA required')
    lines = (reader or ocr)(file)
    if not isinstance(lines, list) or any(not isinstance(x,str) for x in lines):
        raise ValueError('OCR unavailable')
    bad = [k for k,v in FACTS.items() if observation['facts'][k] != v]
    from textcheck import strict_tokens
    expected=graph['plan']['brief']['visible_text'] if node['needs_bible'] else []
    if strict_tokens(' '.join(lines)) != strict_tokens(' '.join(expected)):
        bad.append('unwanted_text' if not expected else 'exact_text')
    rw, rh = map(int,node['ratio'].split(':'))
    if min(width,height) < 256 or abs(width/height-rw/rh) > .02:
        bad.append('dimensions')
    if file_sha(file) != sha:
        raise ValueError('image changed during QA')
    return dict(status='FAIL' if bad else 'PASS', issues=bad, sha256=sha, node_sha256=digest(node),
                observation=observation, ocr_lines=lines, dimensions=[width,height], production_approved=False)


def fresh(graph, require_all=True):
    verify_graph(graph)
    result = {}
    for node in graph['nodes']:
        a = graph['assets'].get(node['id'])
        if not a:
            continue
        file, qfile = local(a['file']), local(a['qa_file'])
        if file_sha(file) != a['sha256'] or file_sha(qfile) != a['qa_sha256']:
            raise ValueError('reference or QA file SHA changed')
        q = read_json(qfile)
        replay = reference_qa(graph, node['id'], file, q['observation'], reader=lambda _:q['ocr_lines'])
        if replay != q or q['status'] != 'PASS':
            raise ValueError('keyframe QA failed or was edited')
        decision(a['approval'], a['sha256'])
        if not a.get('origin',{}).get('source','').startswith('own:') or not a['origin'].get('evidence'):
            raise ValueError('own synthetic reference origin required')
        if any(dep not in result for dep in node['depends_on']) or a['dependencies'] != {d:result[d]['sha256'] for d in node['depends_on']}:
            raise ValueError('reference dependencies changed')
        if node['needs_bible']:
            if not set(node['depends_on']) <= set(graph['bible_anchors']):
                raise ValueError('continuity bible has not approved this shot anchors')
            expected = _bible_sha(graph,result,graph['bible_anchors'])
            decision(graph['bible_approval'] or {}, expected)
            if a.get('bible_sha256') != expected:
                raise ValueError('bible changed since keyframe approval')
        result[node['id']] = a
    if require_all and len(result) != len(graph['nodes']):
        raise ValueError('references not yet approved')
    return result


def approve(graph, node_id, spec):
    assets = fresh(graph, require_all=False)
    node = next(n for n in graph['nodes'] if n['id']==node_id)
    if any(d not in assets for d in node['depends_on']):
        raise ValueError('approve anchors before their keyframes')
    bible_hash = _bible_sha(graph,assets,graph['bible_anchors']) if node['needs_bible'] else None
    if node['needs_bible']:
        decision(graph['bible_approval'] or {}, bible_hash)
    file, qa = local(spec['file']), local(spec['qa_file'])
    result = deepcopy(graph)
    result['assets'][node_id] = dict(file=str(file), qa_file=str(qa), sha256=file_sha(file), qa_sha256=file_sha(qa),
                                    approval=spec['approval'], origin=spec['origin'], bible_sha256=bible_hash,
                                    dependencies={d:assets[d]['sha256'] for d in node['depends_on']})
    fresh(result, require_all=False)
    return result


def generation_batch(graph, node_id, out, state):
    assets = fresh(graph, require_all=False)
    node = next(n for n in graph['nodes'] if n['id']==node_id)
    from static_ratios import check
    check('chatgpt_imagegen', node['ratio'])
    if node_id in assets or any(d not in assets for d in node['depends_on']):
        raise ValueError('generate only a ready, unapproved reference node')
    if node['needs_bible']:
        if not set(node['depends_on']) <= set(graph['bible_anchors']):
            raise ValueError('continuity bible has not approved this shot anchors')
        decision(graph['bible_approval'] or {}, _bible_sha(graph,assets,graph['bible_anchors']))
    out, state = local(out), local(state)
    key = digest(dict(graph=graph, node=node_id))[:20]
    cache = out/('BROLL-IMAGE-'+key)
    with state_lock(cache):
        prior = read_json(cache/'batch-link.json')
        if prior:
            return dict(read_json(local(prior['path'])), path=prior['path'])
        import explore
        from lessons_static import save_items
        it = deepcopy(explore.plan(4, angle='spam_calls', no_refs=True, out=out, state=state)['items'][0])
        refs = image_references(graph,node,assets)
        contract = dict(graph=deepcopy(graph), node=node_id)
        copy={'labels':node['exact_text']} if node['exact_text'] else {}
        it.update(prompt=node['prompt'], hook='', hook_id=None, copy=copy, ratio=node['ratio'], model='chatgpt_imagegen',
                  est_credits=0, refs=refs, kind='broll_reference', textless=not bool(copy),copy_approval=graph['plan']['brief'].get('copy_approval'))
        it['effective_snapshot'].update(broll_image=contract, copy=copy, hook='', hook_id=None, ratio=node['ratio'], refs=refs)
        result = save_items([it], out, state, 'broll_reference', recipe='broll_reference')
        result['path'] = str(out/result['batch_id']/'batch.json')
        write_json(cache/'batch-link.json', dict(path=result['path']))
        return result


def validate_image_item(item):
    c = item['effective_snapshot']['broll_image']
    graph = c['graph']
    assets = fresh(graph, require_all=False)
    node = next(n for n in graph['nodes'] if n['id']==c['node'])
    if node['needs_bible']:
        if not set(node['depends_on']) <= set(graph['bible_anchors']):
            raise ValueError('continuity bible has not approved this shot anchors')
        decision(graph['bible_approval'] or {}, _bible_sha(graph,assets,graph['bible_anchors']))
    refs = image_references(graph,node,assets)
    copy={'labels':node['exact_text']} if node['exact_text'] else {}
    if (item['prompt'] != node['prompt'] or item['ratio'] != node['ratio'] or item['copy'] != copy or
            item['model'] != 'chatgpt_imagegen' or item['est_credits'] != 0 or item['refs'] != refs or
            item['effective_snapshot']['copy'] != copy or item['effective_snapshot']['refs'] != refs or
            item.get('copy_approval') != graph['plan']['brief'].get('copy_approval')):
        raise ValueError('B-roll subscription image contract changed')
    return node


def image_references(graph, node, assets):
    nodes = {n['id']:n for n in graph['nodes']}
    # Existing static transport vocabulary; the exact trait is also in the prompt.
    roles = {'identity':'identity','product geometry':'identity','location':'layout','wardrobe':'style'}
    return [dict(id=d, role=roles[nodes[d]['reference_role']], path=assets[d]['file'], sha256=assets[d]['sha256'])
            for d in node['depends_on']]
