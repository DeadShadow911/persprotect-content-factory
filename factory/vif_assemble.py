# -*- coding: utf-8 -*-
"""Assemble one planned video output (outputs.json) from its fetched stage media (media.json): inputs -> timeline (two-pass captions from
ASR of the real speech) -> render -> QA. Writes <batch>/renders/<output_id>/ (timeline.json, <id>.mp4, qa.json, contact.jpg, ...).
Refuses when a required stage has no verified media; never substitutes other footage."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from core import read_json, write_json  # noqa: E402
import vif_edit as E  # noqa: E402
import vif_qa as Q  # noqa: E402

TEMPLATE_STAGES = {"talking_presenter": ["lipsync"], "sandwich": ["lipsync_a", "voice_a", "voice_b", "insert", "lipsync_c", "voice_c"], "montage": ["voice", "broll"], "chat": [], "text_motion": [], "living_static": []}


class AssembleError(RuntimeError):
    pass


def _media_by_stage(bdir, output_id):
    media = read_json(bdir / "media.json", {}) or {}
    batch = read_json(bdir / "batch.json")
    journal = None
    if batch.get('concept_bridge'):
        import hf_cli as H
        journal = H.J.load_jobs(bdir, H._mini(batch))
    out = {}
    for it in batch["items"]:
        if it.get("output_id") != output_id:
            continue
        if batch.get('concept_bridge'):
            from vif_assets import canonical_index
            index = canonical_index(batch['items'], it['index'])
        else:
            index = it['index']
        m = media.get(str(index))
        if m and (bdir / m["path"]).exists():
            if batch.get('concept_bridge'):
                from vif_assets import trusted_media
                try:
                    H.verify_source(bdir, batch['items'][index], m, journal)
                except (ValueError, H.ArgError) as exc:
                    raise AssembleError(str(exc)) from exc
            out.setdefault(it["stage"], []).append({"path": str((bdir / m["path"]).resolve()),
                                                    "provenance": {"batch_id": batch["batch_id"], "item": it["id"], "model": it["model"],
                                                                   "job_id": m["job_id"], "sha256": m.get("sha256")},
                                                    'beat_ids':it.get('beat_ids',[]), 'visual_subject':it.get('visual_subject')})
    return batch, out


def build_inputs(bdir, output) -> tuple[str, dict]:
    bdir = Path(bdir)
    batch, media = _media_by_stage(bdir, output["id"])
    tpl = output["template"]
    concept = bool(output.get('effective_snapshot'))
    required = ([s['stage'] for s in batch['items'] if s.get('output_id') == output['id']]
                if concept else TEMPLATE_STAGES.get(tpl, []))
    missing = [s for s in required if not media.get(s)]
    if missing:
        raise AssembleError(f"{output['id']}: no verified media for stage(s) {missing}; run submit/wait/fetch first")
    sc = output["script"]
    cta = (sc.get("cta") or "").rstrip(".") or None
    inputs = {"id": output["id"], "title": f"{output['id']} {output['recipe']} {output['angle']}/{output['awareness']}", "script": sc,
              "labels": output.get("labels", []), "hook": output["hook"], "cta": cta, "rehearsal": False, "disclosure": "",
              "notes": {"recipe": output["recipe"], "hook_id": output.get("hook_id"), "reference_ids": output.get("reference_ids", []),
                        "evidence": output.get("evidence", [])}}
    if concept:
        import vif_recipes
        from vif_assets import digest
        research = batch.get('research')
        if research:
            registry = Path(research['file'])
            if not registry.is_file() or E.sha256_file(registry) != research['sha256']:
                raise AssembleError('Research registry changed/missing since plan')
            recipe = vif_recipes.load_recipes(research_file=registry)['recipes'].get(output['recipe'])
        else:
            recipe = vif_recipes.load_recipes(research_file=None)['recipes'].get(output['recipe'])
        r = output['effective_snapshot']['resolved']
        if not recipe or digest({'recipe':recipe,'contract':'concept-isolated-hook/v1'}) != r['recipe_sha256']:
            raise AssembleError('Recipe changed/missing since plan; re-plan with the same research registry')
        inputs.update(concept_snapshot=output['effective_snapshot'], concept_output=output, beat_media={}, recipe_render=recipe)
        inserts = [m for name, entries in media.items() if name.startswith('insert') for m in entries]
        for m in inserts:
            for beat in m['beat_ids']:
                inputs['beat_media'][beat] = m
    if tpl == "talking_presenter":
        clip = media["lipsync"][0]
        voice_dur = None
        if media.get("voice"):
            voice_dur = (E.probe(media["voice"][0]["path"]).get("duration"))
        dur = E.probe(clip["path"]).get("duration") or 0
        end = round(min(dur, voice_dur + 0.25) if voice_dur else dur, 3)
        inputs["clips"] = [{"path": clip["path"], "in": 0.0, "out": end, "provenance": clip["provenance"]}]
    elif tpl == "sandwich":
        segs = []
        for sid, role in (output.get("segment_roles") or {"a": "aroll", "b": "inserts", "c": "aroll"}).items():
            voice = media[f"voice_{sid}"][0]
            vdur = round(E.probe(voice["path"]).get("duration") or 0, 3)
            if concept and (vdur <= 0 or role=='aroll' and vdur>15):
                raise AssembleError(f'Concept segment {sid}: missing audio duration or lipsync speech exceeds 15 s')
            if role == "aroll":
                clip = media[f"lipsync_{sid}"][0]
                cdur = E.probe(clip["path"]).get("duration") or 0
                if concept and cdur+.02 < vdur:
                    raise AssembleError(f'Concept segment {sid}: lipsync clip would truncate checked speech')
                # the clip is cut to its own voice length (+0.15 s breath); its lips were driven by exactly that audio
                end = round(min(cdur, vdur + 0.15), 3)
                has_audio = bool(E.probe(clip["path"]).get("audio"))
                segs.append({"role": "aroll", "segment": sid, "path": clip["path"], "in": 0.0, "out": end, "provenance": clip["provenance"],
                             "audio": None if has_audio else {"path": voice["path"], "in": 0.0, "provenance": voice["provenance"]}})
            else:
                entries = inserts if concept else media.get('insert', [])
                stills = [m["path"] for m in entries] + list(output.get("extra_inserts") or [])
                prov = {m["path"]: m["provenance"] for m in entries}
                prov.update({p: {"source": "existing factory output (read-only)", "path": p} for p in output.get("extra_inserts") or []})
                segs.append({"role": "inserts", "segment": sid, "voice": {"path": voice["path"], "in": 0.0, "out": vdur, "provenance": voice["provenance"]},
                             "stills": stills, "still_provenance": prov})
        inputs["segments"] = segs
    elif tpl == "montage":
        if concept:
            voices = [media['voice_'+s['id']][0] for s in output['effective_snapshot']['resolved']['segments']]
            inputs['voice'] = [{'path':v['path'],'in':0.0,'out':round(E.probe(v['path']).get('duration') or 0,3),'provenance':v['provenance']} for v in voices]
            inputs['stills'] = [m['path'] for m in inserts]
            inputs['still_provenance'] = {m['path']:m['provenance'] for m in inserts}
            return tpl, inputs
        v = media["voice"][0]
        inputs["voice"] = [{"path": v["path"], "in": 0.0, "out": round(E.probe(v["path"]).get("duration") or 0, 3), "provenance": v["provenance"]}]
        inputs["stills"] = [m["path"] for m in media["broll"]]
        inputs["still_provenance"] = {m["path"]: m["provenance"] for m in media["broll"]}
    elif tpl == "chat":
        bd = (media.get("backdrop") or media.get("broll") or [None])[0]
        if bd:
            inputs["backdrop"], inputs["backdrop_provenance"] = bd["path"], bd["provenance"]
        elif output.get("source_static"):
            inputs["backdrop"] = output["source_static"]
        inputs["duration"] = output["duration_s"]
    elif tpl == "text_motion":
        inputs["duration"] = output["duration_s"]
        inputs["hook"] = output["hook"].upper()
    elif tpl == "living_static":
        if not output.get("source_static"):
            raise AssembleError(f"{output['id']}: living_static needs source_static (an existing approved static)")
        inputs["static"] = output["source_static"]
        inputs["duration"] = output["duration_s"]
    return tpl, inputs


def assemble(bdir, output_id, asr=Q.run_asr) -> dict:
    bdir = Path(bdir)
    outputs = {o["id"]: o for o in read_json(bdir / "outputs.json", [])}
    if output_id not in outputs:
        raise AssembleError(f"{output_id} is not an output of {bdir.name}")
    if outputs[output_id].get('effective_snapshot'):
        from vif_copycheck import gate_batch
        gate_batch(read_json(bdir/'batch.json'), list(outputs.values()))
    tpl, inputs = build_inputs(bdir, outputs[output_id])
    rdir = bdir / "renders" / output_id
    rdir.mkdir(parents=True, exist_ok=True)
    write_json(rdir / "inputs.json", inputs)
    speech = tpl in ("talking_presenter", "montage", "sandwich")
    if speech:
        if asr is None:
            if inputs.get('concept_snapshot'):
                Q.save_qa({'pass':False,'approved':False,'checks':[],
                           'states':{k:'UNVERIFIED' for k in ('technical','copy','semantic','text','human')},
                           'error':'ASR missing; no concept render'},rdir)
            raise AssembleError("speech recipe needs ASR for captions")
        tl0 = E.build_timeline(tpl, dict(inputs, words=None), rdir)
        try:
            wav = E.render_audio_mix(tl0, rdir / "mix16k.wav")
            words = asr(wav, rdir / "asr_mix.json").get("words") or []
        except (E.TimelineError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
            if inputs.get('concept_snapshot'):
                Q.save_qa({'pass':False,'approved':False,'checks':[],
                           'states':{k:'UNVERIFIED' for k in ('technical','copy','semantic','text','human')},
                           'error':str(exc)},rdir)
                raise AssembleError('Concept audio/ASR unavailable: '+str(exc)) from exc
            raise
        if inputs.get('concept_snapshot'):
            import vif_brand
            checked = vif_brand.speech_check(outputs[output_id], words)
            write_json(rdir/'speech_check_mix.json', checked)
            if checked['status'] != 'PASS':
                Q.save_qa({'pass':False,'approved':False,'checks':[],
                           'states':dict(technical='UNVERIFIED',copy=checked['status'],semantic='UNVERIFIED',text='UNVERIFIED',human='UNVERIFIED'),
                           'speech_check':checked,'error':'Post-ASR copy gate; no concept render'},rdir)
                raise AssembleError('Post-ASR copy gate: '+str(checked['issues']))
            inputs['speech_check'] = checked
            al = {'words':vif_brand.checked_alignment(inputs['script']['spoken'], words), 'mismatches':[]}
        else:
            al = E.align_script(inputs["script"]["spoken"], words, Q.HOMOPHONES)
        write_json(rdir / "caption_alignment.json", {"mismatches": al["mismatches"], "words": al["words"]})
        tl = E.build_timeline(tpl, dict(inputs, words=al["words"], words_source="asr aligned to script spelling"), rdir)
        (rdir / "mix16k.wav").unlink(missing_ok=True)
    else:
        tl = E.build_timeline(tpl, inputs, rdir)
    res = E.render(tl, rdir)
    asr_error = None
    try:
        final_words = asr(res["video"], rdir / "asr_words.json").get("words") if speech else None
    except (RuntimeError,OSError,subprocess.SubprocessError) as exc:
        if not inputs.get('concept_snapshot'): raise
        final_words = None
        asr_error = str(exc)
    qa = Q.qa_video(res["video"], tl, asr_words=final_words)
    if asr_error: qa['asr_error'] = asr_error
    Q.save_qa(qa, rdir)
    bind_qa(rdir)
    return {"render_dir": str(rdir), "video": res["video"], "qa": qa}


def cmd_assemble(a):
    bdir = Path(a.batch)
    ids = [x for x in (a.output or "").split(",") if x] or [o["id"] for o in read_json(bdir / "outputs.json", [])]
    bad = 0
    for oid in ids:
        try:
            rep = assemble(bdir, oid)
        except (AssembleError, E.TimelineError, RuntimeError) as e:
            print(f"{oid}: NOT assembled: {e}", file=sys.stderr)
            bad += 1
            continue
        if rep['qa'].get('states'):
            print(f"{oid}: QA {rep['qa']['states']} -> {rep['video']}")
        else:
            print(f"{oid}: {'QA PASS' if rep['qa']['pass'] else 'QA FAIL ' + str([c['name'] for c in rep['qa']['checks'] if not c['ok']])} -> {rep['video']}")
        bad += 0 if rep["qa"]["pass"] else 1
    return 0 if not bad else 4


def register(sp, common):
    s = sp.add_parser("assemble"); common(s)
    s.add_argument("--batch", required=True, help='batch directory'); s.add_argument("--output", help="comma-separated output ids (default: all of the batch)")
    s.set_defaults(fn=cmd_assemble)
    s = sp.add_parser('preflight'); common(s)
    s.add_argument('--batch', required=True, help='batch directory'); s.add_argument('--phase', help='experiment phase label'); s.add_argument('--outputs', help='comma-separated output IDs')
    s.add_argument('--fixtures', help='optional historical fixture manifest; preview only')
    s.set_defaults(fn=cmd_preflight)


def bind_qa(rdir):
    """Bind executor phase gate to the actual video/timeline checked by QA."""
    from vif_assets import digest
    tl = read_json(Path(rdir) / 'timeline.json', {}) or {}
    qp = Path(rdir) / 'qa.json'
    qa = read_json(qp, {}) or {}
    video = Path(rdir) / (str(tl.get('id')) + '.mp4')
    if qa and tl and video.is_file():
        qa.update(video_sha256=E.sha256_file(video), timeline_sha256=digest(tl))
        bdir = Path(rdir).parent.parent
        batch = read_json(bdir / 'batch.json', {}) or {}
        if batch.get('concept_bridge'):
            import hf_cli as H
            from vif_assets import canonical_index
            journal = H.J.load_jobs(bdir, H._mini(batch))
            media = read_json(bdir / 'media.json', {}) or {}
            sources = {}
            try:
                for item in batch['items']:
                    if item.get('output_id') != tl['id']: continue
                    source = batch['items'][canonical_index(batch['items'], item['index'])]
                    record = media.get(str(source['index']))
                    H.verify_source(bdir, source, record, journal)
                    sources[str(source['index'])] = dict(job_id=record['job_id'], sha256=record['sha256'])
                qa['sources_sha256'] = digest(sources)
            except (ValueError, H.ArgError) as exc:
                qa['states']['technical'] = 'FAIL'
                qa['source_error'] = str(exc)
                qa['pass'] = qa['approved'] = False
        write_json(qp, qa)


def _offline_ffmpeg(args, cwd=None):
    try:
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', *args], cwd=cwd,
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
    except OSError as exc:
        raise AssembleError('local preflight ffmpeg unavailable: ' + str(exc)) from exc
    if r.returncode:
        raise AssembleError('local preflight ffmpeg failed: ' + r.stderr[-800:])


def preflight(bdir, phase=None, outputs=None, fixtures=None, ocr_engine=None):
    """Offline pixels only. Private journal/media, silent placeholders or historical fixtures.

    No executor, ledger, ASR approval, asset cache or production renders are touched.
    Synthetic script timings describe layout, never evidence of recognized speech.
    """
    import copy
    import shutil
    import uuid
    import hf_cli as H
    import vif_brand as B
    from vif_assets import digest
    bdir = Path(bdir)
    batch, _ = H.load_gen_batch(bdir)
    if not batch.get('concept_bridge'):
        raise AssembleError('preflight requires a concept batch')
    H.copy_gate(batch, bdir)
    selection = H.selected_indexes(batch, bdir, phase=phase, outputs=outputs)
    selected = {it['output_id'] for it in batch['items'] if it['index'] in selection}
    planned = read_json(bdir / 'outputs.json')
    root = bdir / 'preflight' / ('PREVIEW-' + uuid.uuid4().hex[:8])
    inputs_dir = root / 'fixtures'
    inputs_dir.mkdir(parents=True)
    write_json(root / 'preview.json', {'preview': True, 'packagable': False,
                                      'warning': 'PREVIEW: placeholder/historical media; synthetic timing; no creative/speech approval'})
    write_json(inputs_dir / 'batch.json', dict(batch, preflight=True, dry=True))
    write_json(inputs_dir / 'outputs.json', planned)
    fixture_records = (read_json(Path(fixtures)).get('records', {}) if fixtures else {})
    journal = H.J.load_jobs(inputs_dir, H._mini(batch))
    media = {}
    by_output = {o['id']: o for o in planned}
    for it in batch['items']:
        if it.get('reuse_of') is not None:
            continue
        o = by_output[it['output_id']]
        segment = it.get('segment') or it['stage'].split('_')[-1]
        duration = o['script'].get('segment_est_s', {}).get(segment, 3.0)
        if it['kind'] == 'video': duration += .15
        ext = {'image': 'png', 'audio': 'wav', 'video': 'mp4'}[it['kind']]
        f = inputs_dir / (it['id'] + '.' + ext)
        fixture = fixture_records.get(it['stage'])
        if fixture:
            source = Path(fixture['fixture_path'])
            if H._sha(source) != fixture['sha256']:
                raise AssembleError('fixture hash differs from historical manifest')
            f = f.with_suffix(source.suffix)
            shutil.copyfile(source, f)
        elif it['kind'] == 'image':
            color = ['#596779', '#69734C', '#746078', '#536E77'][it['index'] % 4]
            _offline_ffmpeg(['-f', 'lavfi', '-i', f'color=c={color}:s=1080x1920', '-frames:v', '1', str(f)])
        elif it['kind'] == 'audio':
            _offline_ffmpeg(['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono', '-t', str(duration), str(f)])
        else:
            _offline_ffmpeg(['-f', 'lavfi', '-i', f'color=c=#596779:s=1080x1920:r=30:d={duration}',
                             '-an', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(f)])
        jid = str(uuid.uuid4())
        probe = H.ffprobe(f)
        if not probe:
            raise AssembleError('placeholder/fixture ffprobe unavailable')
        journal['jobs'][str(it['index'])] = dict(status='completed', job_id=jid,
                                                url='https://preview.invalid/local-placeholder', attempts=[])
        media[str(it['index'])] = dict(path=f.name, job_id=jid, sha256=H._sha(f), bytes=f.stat().st_size,
                                     probe=probe, rights='licensed', input_sha256=it['input_sha256'],
                                     preview=True, provenance='offline layout fixture, never a service result')
    H.J.save_jobs(inputs_dir, journal, {it['index'] for it in batch['items']})
    write_json(inputs_dir / 'media.json', media)
    result = []
    for o in planned:
        if o['id'] not in selected:
            continue
        rd = root / o['id']
        rd.mkdir()
        tpl, inputs = build_inputs(inputs_dir, o)
        # The second-pass concept editor uses measured words to place every beat.
        # These words are expressly synthetic layout timing; no ASR is claimed.
        words, cursor = [], 0.0
        for seg in inputs.get('segments', []):
            duration = ((seg['out'] - seg['in']) if seg['role'] == 'aroll' else seg['voice']['out'])
            tokens = o['script']['segments'][seg['segment']].split()
            words.extend({'w':w, 's':cursor + duration*i/len(tokens),
                          'e':cursor + duration*(i+.9)/len(tokens)} for i,w in enumerate(tokens))
            cursor += duration
        if not words:  # montage audio segments
            for voice, segment in zip(inputs.get('voice', []), o['effective_snapshot']['resolved']['segments']):
                duration = voice['out']
                tokens = o['script']['segments'][segment['id']].split()
                words.extend({'w':w, 's':cursor+duration*i/len(tokens),
                              'e':cursor+duration*(i+.9)/len(tokens)} for i,w in enumerate(tokens))
                cursor += duration
        inputs.update(words=words, words_source='PREVIEW synthetic layout timings', rehearsal=True,
                      disclosure='PREVIEW - placeholder/historical media, synthetic timing')
        # Layout gate validates the frozen strings only; production QA remains UNVERIFIED.
        inputs['speech_check'] = dict(status='PASS', issues=[], evidence='PREVIEW synthetic strings, not ASR')
        tl = E.build_timeline(tpl, inputs, rd)
        tl['preflight'] = True
        Q.save_qa(dict(preview=True, approved=False, **{'pass':False},
                       states={k:'UNVERIFIED' for k in ('technical','copy','semantic','text','human')}), rd)
        rendered = E.render(tl, rd)
        stamp = copy.deepcopy(tl)
        stamp.pop('concept_snapshot', None)
        stamp['captions'] = {'cues': []}
        stamp['overlays'] = [{'text':'PREVIEW - LOCAL FIXTURES', 'start':0, 'end':tl['duration'],
                              'style':'label', 'pos':[540,100], 'opacity':1}]
        E.write_ass(stamp, rd / 'preview.ass')
        marked = rd / 'marked.mp4'
        _offline_ffmpeg(['-i', Path(rendered['video']).name, '-vf', 'subtitles=preview.ass:fontsdir=fonts',
                         '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-c:a', 'copy', marked.name], cwd=rd)
        marked.replace(Path(rendered['video']))
        tl['preflight'] = True
        tl['speech_check'] = dict(status='UNVERIFIED', issues=['PREVIEW: synthetic timing, no ASR evidence'])
        tl['render_binding'] = B.binding(tl)
        write_json(rd / 'timeline.json', tl)
        text = Q.rendered_text(rendered['video'], tl, engine=ocr_engine)
        qa = dict(preview=True, pass_=False, approved=False, states={k:'UNVERIFIED' for k in
                  ('technical', 'copy', 'semantic', 'text', 'human')}, text_check=text,
                  warning='PREVIEW raster OCR only; never production approval')
        qa['pass'] = False
        qa.pop('pass_')
        Q.save_qa(qa, rd)
        result.append(dict(output=o['id'], preview=True, video=rendered['video'], text=text['status']))
    write_json(root / 'result.json', result)
    return result


def cmd_preflight(a):
    try:
        result = preflight(a.batch, phase=a.phase, outputs=a.outputs, fixtures=a.fixtures)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result and all(r['text'] == 'PASS' for r in result) else 4
    except (AssembleError, E.TimelineError, ValueError, OSError, RuntimeError) as exc:
        print('PREVIEW preflight incomplete: ' + str(exc), file=sys.stderr)
        return 4
