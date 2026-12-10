"""Settled PNGs and their independent, music-free review lifecycle (BRIEF-30 S1).

`anim still` captures the final settled DOM frame of each spec (no video, no
ffmpeg render, 0 credits) to <batch>/stills/<id>.png, then runs four checks:
technical (full PNG decode + exact canvas size), layout (the same DOM gates as
video at the one settled pose), copy (spec validation without the music gate)
and text (Windows OCR of the full still against DOM role lines with the existing
spatial comparator; any contradiction is UNVERIFIED, never PASS). A still has no
music, so there is no `rights` check. Verdicts bind to the PNG's SHA-256;
export takes only human-approved stills whose four checks PASS.
"""
from __future__ import annotations

import copy
import re
import shutil
from pathlib import Path

from anim_compile import Refusal, digest, file_hash, read, validate_spec
from anim_qa import aggregate, layout_qa, result, role_regions
from core import now_iso, state_lock, write_json

CHECKS = ('technical', 'layout', 'copy', 'text')
AGENT_RE = re.compile(r'claude|codex|agent|assistant', re.I)


def compose_batch(batch, manifest, rasterizer=None, engine=None):
    """Lesson method 2: same local Chromium still engine, without adding anim-pack templates.

    The approved image is kept intact. The profile ROI is a measured text container;
    overflow and full-image OCR remain QA failures, and visual approval stays pending.
    """
    import base64
    import hashlib
    import html
    from imagecheck import read_dimensions, verify_image
    from textcheck import ocr, compare, expected_strings
    from anim_art import norm_box
    from anim_compile import RATIOS
    batch=Path(batch);dest=batch/'stills';dest.mkdir(parents=True,exist_ok=True)
    def render(browser):
        results=read(dest/'qa.json') if (dest/'qa.json').exists() else {}
        for item in manifest['items']:
            source=Path(item['source_file'])
            if hashlib.sha256(source.read_bytes()).hexdigest()!=item['source_sha256']:raise ValueError('compose source changed')
            roi=norm_box(item['roi'],'compose ROI');w,h=RATIOS[item['ratio']]
            media=dest/(item['id']+'.png')
            if rasterizer:evidence=rasterizer(item,media)
            else:
                font='Georgia, serif' if item['typography']=='serif' else 'Arial, sans-serif'
                blocks=''.join('<div class="'+role+'">'+html.escape(item['copy'][role])+'</div>' for role in ('hook','sub','cta') if item['copy'].get(role))
                doc=('<!doctype html><meta charset="utf-8"><style>body{margin:0}img{position:absolute;width:100%;height:100%;object-fit:contain}'
                     f'main{{position:absolute;left:{roi[0]*100}%;top:{roi[1]*100}%;width:{roi[2]*100}%;height:{roi[3]*100}%;'
                     f'font-family:{font};color:#16181b;background:#ffffffed;box-sizing:border-box;padding:20px;display:flex;flex-direction:column;gap:22px;overflow:hidden}}'
                     '.hook{font-size:64px;font-weight:bold}.sub{font-size:36px}.cta{font-size:34px;font-weight:bold;margin-top:auto}</style>'
                     '<img src="data:image/png;base64,'+base64.b64encode(source.read_bytes()).decode('ascii')+'"><main>'+blocks+'</main>')
                page=browser.browser.new_page();page.set_viewport_size({'width':w,'height':h});page.set_content(doc)
                page.evaluate('async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()))}')
                evidence=page.evaluate('()=>({overflow:[...document.querySelectorAll("main,main div")].some(e=>e.scrollHeight>e.clientHeight+1||e.scrollWidth>e.clientWidth+1)})')
                page.screenshot(path=str(media));page.close()
            technical_ok=verify_image(media)['ok'] and read_dimensions(media)==(w,h)
            lines=(engine or ocr)(media)
            checked=compare(expected_strings(item),lines) if lines is not None else {'status':'unverified'}
            checked['status']=checked['status'].upper()
            from prompt_builder import load_presets,check_guardrails
            p=load_presets()
            check_guardrails(item['copy'],item['hook'],p['guardrails'],p['angles'][item['angle']]['proof_points'],False)
            checks=dict(technical={'status':'PASS' if technical_ok else 'FAIL'},layout={'status':'FAIL' if evidence.get('overflow',True) else 'PASS'},copy={'status':'PASS'},text=checked)
            results[item['id']]=dict(checks,status=aggregate(checks),visual_review='pending',spec_sha256=digest(item),media_sha256=hashlib.sha256(media.read_bytes()).hexdigest(),credits=0)
        write_json(dest/'qa.json',results);return results
    if rasterizer:return render(None)
    from anim_render import ChromiumStates
    with ChromiumStates(batch,check_music=False) as browser:return render(browser)


def compose_verdict(batch,iid,value,reviewer,reason):
    from core import unattended
    if unattended() or not reviewer.strip() or AGENT_RE.search(reviewer) or value not in ('approve','reject','rework'):raise ValueError('human still verdict required')
    batch=Path(batch);manifest=read(batch/'compose-manifest.json')
    item=next((it for it in manifest['items'] if it['id']==iid),None)
    if not item:raise ValueError('unknown composed still')
    media=batch/'stills'/(iid+'.png')
    with state_lock(batch):
        path=batch/'stills/verdicts.json';data=read(path) if path.exists() else {}
        data[iid]=dict(v=value,reviewer=reviewer,reason=reason,at=now_iso(),media_sha256=file_hash(media),spec_sha256=digest(item));write_json(path,data)
    return data[iid]


def compose_export(batch):
    batch=Path(batch);manifest=read(batch/'compose-manifest.json');qa=read(batch/'stills/qa.json')
    vp=batch/'stills/verdicts.json';verdicts=read(vp) if vp.exists() else {};records=[]
    for item in manifest['items']:
        iid=item['id'];v=verdicts.get(iid,{})
        if v.get('v')!='approve':continue
        media=batch/'stills'/(iid+'.png');q=qa.get(iid,{})
        if q.get('status')!='PASS' or q.get('spec_sha256')!=digest(item) or q.get('media_sha256')!=file_hash(media):raise ValueError('compose QA stale or not PASS')
        if v.get('media_sha256')!=file_hash(media) or v.get('spec_sha256')!=digest(item) or not v.get('reviewer') or AGENT_RE.search(v['reviewer']):raise ValueError('compose human approval stale')
        if file_hash(Path(item['source_file']))!=item['source_sha256']:raise ValueError('compose source changed')
        records.append(dict(item,qa=q,human=v))
    if not records:raise ValueError('no human-approved composed stills')
    dest=batch/'export-stills';dest.mkdir(exist_ok=True)
    for it in records:shutil.copy2(batch/'stills'/(it['id']+'.png'),dest/(it['id']+'.png'))
    write_json(dest/'manifest.json',dict(batch_id=manifest['batch_id'],items=records,credits=0));return dest


def still_key(spec):
    """Spec identity for a still: video QA writes spec['qa'] and must not stale a still."""
    return digest(dict(spec, qa={}))


def technical(spec, media):
    from imagecheck import verify_image, read_dimensions
    if not Path(media).is_file():
        return result(['missing still'])
    integrity = verify_image(media)
    size = read_dimensions(media)
    issues = []
    if not integrity['ok'] or integrity['check'] != 'png-full':
        issues.append('invalid PNG: ' + str(integrity.get('reason')))
    if size != (spec['canvas']['width'], spec['canvas']['height']):
        issues.append('wrong canvas size')
    return result(issues, size=list(size) if size else None, integrity=integrity)


def text_check(spec, media, evidence, gate, engine=None, workdir=None):
    """Full-still OCR. Editable templates: words are assigned to DOM role lines
    (reading order between roles is irrelevant, orphans/conflicts -> UNVERIFIED).
    L0 baked sources: ordered comparison against the approved expected strings."""
    from textcheck import robust_compare
    work = Path(workdir or Path(media).parent / 'qa-frames')
    work.mkdir(parents=True, exist_ok=True)
    frame = work / Path(media).name   # OCR retries write their variants here, not next to the still
    shutil.copyfile(media, frame)
    if spec['editable_text']:
        regions = role_regions(spec, evidence.get('layout'), evidence['settled_time_s'])
        expected = ' '.join(r['text'] for r in regions)
        checked = robust_compare(frame, expected, engine, allow_downscale=False, readiness=gate, regions=regions)
        checked['regions'] = regions
    else:
        expected = ' '.join(spec['source']['expected_strings'])
        checked = robust_compare(frame, expected, engine, allow_downscale=False)
    if checked.get('status') not in ('PASS', 'FAIL'):
        checked['status'] = 'UNVERIFIED'
    checked.update(expected=expected, frame=str(frame), comparator='spatial-role-lines' if spec['editable_text'] else 'ordered')
    from production import text_qa_policy
    return text_qa_policy(spec, checked, spec.get('copy', {}))


def qa_still(spec, media, evidence, engine=None):
    checks = {'technical': technical(spec, media)}
    try:
        validate_spec(spec, check_music=False)
        checks['copy'] = result()
    except Refusal as exc:
        checks['copy'] = result([str(exc)])
    # DOM boxes are measured before the camera transform; the same gates then
    # evaluate exactly the one settled pose, without animation excursions.
    settled = copy.deepcopy(spec)
    settled['keyframes'] = [evidence['camera']]
    for layer in settled['layers']:
        layer['motion'] = {'preset': 'none'}
    checks['layout'] = layout_qa(settled, evidence.get('layout'))
    if checks['technical']['status'] == 'PASS':
        try:
            checks['text'] = text_check(spec, media, evidence, checks['layout'], engine)
        except (OSError, ValueError) as exc:
            checks['text'] = result(verified=False, reason=str(exc))
    else:
        checks['text'] = result(verified=False, reason='no valid still to read')
    status = aggregate(checks)
    checks.update(status=status, spec_sha256=still_key(spec), media_sha256=file_hash(media) if Path(media).is_file() else None,
                  settled_time_s=evidence['settled_time_s'], music='not used', credits=0)
    return checks


def still_batch(batch, only=None, rasterizer=None, engine=None):
    lesson=read(Path(batch)/'batch.json') if (Path(batch)/'batch.json').exists() else {}
    if lesson.get('mode')=='static_formats':
        from static_format_render import render_batch
        return render_batch(batch,only,rasterizer,engine)
    if lesson.get('mode')=='compose':
        if only and not set(only)<={it['id'] for it in lesson['items']}:raise ValueError('unknown composed still ID')
        if only:lesson=dict(lesson,items=[it for it in lesson['items'] if it['id'] in only])
        return compose_batch(batch,lesson,rasterizer,engine)
    """Capture + QA. `rasterizer(spec, media) -> evidence` replaces Chromium in tests."""
    from anim import inside, load_pack
    batch = inside(batch)
    pack = load_pack(batch, check_music=False)
    ids = {s['id'] for s in pack['specs']}
    if only and not set(only) <= ids:
        raise Refusal('unknown_id', sorted(set(only) - ids))
    dest = batch / 'stills'
    dest.mkdir(exist_ok=True)
    with state_lock(batch):
        qa = read(dest / 'qa.json') if (dest / 'qa.json').exists() else {}
        def produce(render):
            for spec in pack['specs']:
                if only and spec['id'] not in only:
                    continue
                media = dest / (spec['id'] + '.png')
                evidence = render(spec, media)
                qa[spec['id']] = qa_still(spec, media, evidence, engine)
                write_json(dest / (spec['id'] + '.layout.json'), evidence)
                write_json(dest / 'qa.json', qa)
        if rasterizer:
            produce(rasterizer)
        else:
            from anim_render import ChromiumStates
            with ChromiumStates(batch, check_music=False) as browser:   # same scratch as render
                produce(browser.still)
    return qa


def record_verdict(batch, iid, verdict, reviewer, reason=''):
    """Human verdict bound to the still's current PNG bytes."""
    if (read(Path(batch)/'batch.json') if (Path(batch)/'batch.json').exists() else {}).get('mode')=='static_formats':
        from static_format_render import verdict as format_verdict
        return format_verdict(batch,iid,verdict,reviewer,reason)
    if (Path(batch)/'compose-manifest.json').exists():return compose_verdict(batch,iid,verdict,reviewer,reason)
    from anim import inside, load_pack
    batch = inside(batch)
    pack = load_pack(batch, check_music=False)
    if iid not in {s['id'] for s in pack['specs']} or not reviewer.strip() or AGENT_RE.search(reviewer):
        raise Refusal('human_verdict_required', iid, 4)
    media = batch / 'stills' / (iid + '.png')
    if not media.is_file():
        raise Refusal('missing_still', iid, 4)
    with state_lock(batch):
        path = batch / 'stills' / 'verdicts.json'
        data = read(path) if path.exists() else {}
        data[iid] = dict(v=verdict, reviewer=reviewer, reason=reason, at=now_iso(), media_sha256=file_hash(media))
        write_json(path, data)
    return data[iid]


def export_gate(spec, media, checks, verdict):
    """One approved still: fresh QA of these exact bytes, four PASS, human approve."""
    if not media.is_file():
        raise Refusal('missing_still', spec['id'], 4)
    current = file_hash(media)
    if not checks or checks.get('spec_sha256') != still_key(spec) or checks.get('media_sha256') != current:
        raise Refusal('qa_stale', spec['id'], 4)
    from production import text_qa_policy
    checks['text'] = text_qa_policy(spec, checks.get('text'), spec.get('copy', {}), require_evidence=True)
    status = aggregate({k: checks.get(k, {'status': 'UNVERIFIED'}) for k in CHECKS})
    if status != 'PASS':
        raise Refusal('qa_export_gate', f"{spec['id']}: {status}", 4)
    if (not verdict or verdict.get('v') != 'approve' or verdict.get('media_sha256') != current
            or not verdict.get('at') or not str(verdict.get('reviewer', '')).strip()
            or AGENT_RE.search(str(verdict.get('reviewer', '')))):
        raise Refusal('human_verdict_required', spec['id'], 4)
    return current


def export_stills(batch):
    """Export every still a human approved; each one must pass `export_gate`.
    Stills without an approve (none/reject/rework) are skipped and listed; an
    approved still with stale or non-PASS QA refuses the whole export; nothing
    approved -> refusal. No music gate: a still has no audio."""
    if (read(Path(batch)/'batch.json') if (Path(batch)/'batch.json').exists() else {}).get('mode')=='static_formats':
        from static_format_render import export
        return export(batch)
    if (Path(batch)/'compose-manifest.json').exists():return compose_export(batch)
    from anim import inside, load_pack
    batch = inside(batch)
    pack = load_pack(batch, check_music=False)
    from core import warn_duplicate_ids
    warn_duplicate_ids(batch.parent, [s['id'] for s in pack['specs']])
    src = batch / 'stills'
    qa = read(src / 'qa.json') if (src / 'qa.json').exists() else {}
    verdicts = read(src / 'verdicts.json') if (src / 'verdicts.json').exists() else {}
    records, skipped = [], []
    for spec in pack['specs']:
        iid = spec['id']
        verdict = verdicts.get(iid)
        if not verdict or verdict.get('v') != 'approve':
            skipped.append(dict(id=iid, verdict=(verdict or {}).get('v')))
            continue
        media = src / (iid + '.png')
        sha = export_gate(spec, media, qa.get(iid, {}), verdict)
        records.append(dict(id=iid, name=iid + '.png', concept=spec['concept_ref'], canvas=spec['canvas'],
                            template=spec['template'], layout_variant=spec['layout_variant'], variation=spec['variation'],
                            visible_role_manifest=spec['visible_role_manifest'], spec_sha256=still_key(spec),
                            media_sha256=sha, qa=qa[iid], human=verdict))
    if not records:
        raise Refusal('human_verdict_required', 'no approved still in this batch', 4)
    dest = batch / 'export-stills'
    dest.mkdir(exist_ok=True)
    for item in records:
        shutil.copyfile(src / item['name'], dest / item['name'])
    write_json(dest / 'manifest.json', dict(batch_id=pack['batch_id'], media_type='still', credits=0, music=None,
                                            items=records, skipped=skipped))
    return dest
