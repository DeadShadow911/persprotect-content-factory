"""Lesson 4 adherence audit (BRIEF-46): one run measured against the lesson, rule by rule.

The lessons registry answers "does the factory have this technique"; this audit answers "did THIS run follow it".
Each rule cites the line of the source (lesson.md or META-PROMPT v2.3) and reads an artifact of the run.

What the score is and is not. It is the share of these rules that this run passed - a reading of the lesson by the
factory, reviewed by the Codex critic - not a measure of creative quality. Three layers answer different questions:
  structure (A, B, D)  the card, the image prompt and the video request are the catalog compiler's own output for this
                       run and name the elements the lesson lists; whether the catalog prose is good physics is not
                       judged here - tests and the critic review the catalog apart;
  frame (C)            a vision critic inspected the actual keyframe;
  clip (E)             a vision critic inspected frames of the actual video, and ffprobe read its sound and length.
Evidence is bound to the run: the image prompt must be the text that was sent, the QC must hash to this card and this
image, the request must equal the compiler output for this QC (model, prompt, parameters, media file), the video must
be the file that the job of that request returned (batch.json -> the sent attempt in jobs.json -> media.json), the video
QC must hash to this video and this card. A rule with
no bound evidence is not passed: the score is passed / all rules, never passed / evaluated.
"""
import re
from pathlib import Path

MP='urok-4/meta-prompt_ad_hook_builder_v2.md'
LS='urok-4/lesson.md'
RULE4='factory/AGENTS.md (rule 4: ad copy only from the hook bank)'
CARD_FIELDS=('hook','object','text_method','protected_zone','deforming_zone','secondary_motion','visual_payoff','camera_logic','sound_logic','target_video_model','grade')
CYRILLIC=re.compile('[Ѐ-ӿ]')


def _words(text):return len(str(text).split())


def _request(doc):
    """Normalize batch.json / request-preview.json to prompt, params, media fields and the SHA of the bound frame."""
    if not doc:return None
    if 'items' in doc:
        it=doc['items'][0];bound=it.get('bound_media') or []
        media=it.get('media') or {}
        return dict(prompt=it.get('prompt') or '',params=dict(it.get('params') or {}),media=sorted(media.keys()),items=len(doc['items']),model=it.get('model'),
                    paths=[str(x) for v in media.values() for x in (v if isinstance(v,list) else [v])],doc=doc,
                    frame_sha256=bound[0].get('sha256') if len(bound)==1 else None)
    payload=doc.get('payload') or (doc.get('request_review') or {}).get('payload')
    if payload:
        fields=[k for k in ('start_image','end_image','image_references','video_references','audio_references') if payload.get(k)]
        rows=[r for v in (doc.get('media') or (doc.get('request_review') or {}).get('media') or {}).values() for r in v]
        return dict(prompt=payload.get('prompt') or '',params={k:v for k,v in payload.items() if k not in fields+['prompt']},media=fields,items=1,model=doc.get('model'),
                    paths=[str(x) for k in fields for x in (payload[k] if isinstance(payload[k],list) else [payload[k]])],doc=doc,
                    frame_sha256=rows[0].get('sha256') if len(rows)==1 else None)
    return None


def _sections(prompt):
    from physical_hook import SECTIONS
    found=[m.start() for k in SECTIONS for m in [re.search(r'(?m)^'+re.escape(k)+r'$',prompt)] if m]
    return len(found)==len(SECTIONS) and found==sorted(found)


def _section(prompt,name):
    from physical_hook import SECTIONS
    m=re.search(r'(?m)^'+re.escape(name)+r'$\n(.*?)(?=\n\n(?:'+'|'.join(map(re.escape,SECTIONS))+r')\n|\Z)',prompt,re.S)
    return m[1] if m else ''


def _probe(video):
    if not video or not Path(video).is_file():return None
    try:
        from creative_control.tixu_zoom import probe
        info=probe(video)
        return dict(audio=any(s.get('codec_type')=='audio' for s in info.get('streams',[])),duration=float(info['format']['duration']))
    except (OSError,ValueError,KeyError):return None


def _fetched(batch_dir,video,request):
    """request -> its batch -> the attempt that was actually sent -> the job -> the bytes that job returned.

    batch.json in the folder is the request that was audited; jobs.json holds the sent attempt (its fingerprint carries the
    model, the prompt and the SHA of the frame) and the job id; media.json, written by fetch, holds the SHA of the file.
    """
    from core import read_json
    from lesson_models import sha
    from provider_request import plan_hash
    folder=Path(batch_dir)
    if not all((folder/name).is_file() for name in ('batch.json','jobs.json','media.json')):return False
    try:
        batch=read_json(folder/'batch.json');item=batch['items'][0]
        # The audited request is this batch, whole: same document, and an item whose own plan hash still holds.
        if {k:v for k,v in request['doc'].items() if k!='path'}!=batch or len(batch['items'])!=1 or plan_hash(item)!=item.get('request_plan_sha256'):return False
        journal=read_json(folder/'jobs.json');index=str(item['index'])
        job=journal['jobs'][index];rows=read_json(folder/'media.json');row=rows[index]
        sent=next(a for a in job['attempts'] if a.get('job_id')==job['job_id'])['request_fingerprint']
        # The sent fingerprint in full: model, prompt, every parameter, and the media by field name, count and SHA.
        # Media as the plan bound it: absolute path and SHA per file, in the order of the media fields; the file must still hash the same.
        bound=list(item['bound_media']);media={}
        for field,paths in item['media'].items():
            count=len(paths) if isinstance(paths,list) else 1
            media[field]=[dict(sha256=r['sha256']) for r in bound[:count]];bound=bound[count:]
        if bound or any(not Path(r['path']).is_file() or sha(r['path'])!=r['sha256'] for r in item['bound_media']):return False
        wanted=dict(item['params'],prompt=' '.join(item['prompt'].split()),**media)
        actual=dict(sent['params'],prompt=' '.join(str(sent['params'].get('prompt','')).split()))
        digest=sha(video)
        return (journal.get('batch_id')==batch['batch_id'] and sent['model']==item['model'] and actual==wanted
                and job.get('status')=='completed' and job.get('media_sha256')==digest and set(rows)=={index}
                and row.get('index')==item['index'] and row.get('id')==item['id'] and row.get('job_id')==job['job_id']
                and row.get('sha256')==digest and row.get('kind')=='video')
    except (KeyError,StopIteration,TypeError,ValueError,OSError):return False


def _bind(card,prompt,image,qc,request,video_qc,video,batch_dir=None):
    """Tie every artifact to this run; whatever cannot be tied is dropped and its rules get no evidence."""
    from lesson_models import digest,sha
    notes=[]
    image=Path(image) if image else None
    if image is not None and not image.is_file():image=None;notes.append('image file not found')
    if qc is not None:
        if qc.get('qc_sha256')!=digest({k:v for k,v in qc.items() if k!='qc_sha256'}):qc=None;notes.append('QC dropped: its own hash does not match')
        elif qc.get('card_sha256')!=digest(card):qc=None;notes.append('QC dropped: it was made for another card')
        elif image is None:qc=None;notes.append('QC dropped: no keyframe file to bind it to')
        elif sha(image)!=qc.get('image_sha256'):qc=None;notes.append('QC dropped: it was made for another image')
    if request is not None and 'items' not in request and batch_dir is not None and (Path(batch_dir)/'batch.json').is_file():
        # A request-preview.json stands for the batch beside it when that batch carries the very same prompt.
        from core import read_json
        beside=read_json(Path(batch_dir)/'batch.json');shown=_request(request);same=_request(beside) if len(beside.get('items',[]))==1 else None
        # The preview and the batch must be one request: model, prompt, every parameter, media fields and the SHA of the frame.
        if shown and same and all(shown[k]==same[k] for k in ('model','prompt','params','media','frame_sha256')) and shown['frame_sha256']:request=beside
        else:notes.append('request preview does not match the batch beside it')
    request=_request(request)
    video=Path(video) if video else None
    if video is not None and not video.is_file():video=None;notes.append('video file not found')
    if video is not None and (request is None or batch_dir is None or not _fetched(batch_dir,video,request)):
        video=None;notes.append('video dropped: it is not the file that the job of this request returned (batch.json, jobs.json, media.json)')
    if video_qc is not None:
        if video is None:video_qc=None;notes.append('video QC dropped: no video of this request to bind it to')
        elif sha(video)!=video_qc.get('video_sha256'):video_qc=None;notes.append('video QC dropped: it was made for another video')
        elif video_qc.get('card_sha256')!=digest(card):video_qc=None;notes.append('video QC dropped: it was made for another card')
    return dict(card=card,prompt=prompt,qc=qc,image=image,request=request,video_qc=video_qc,probe=_probe(video),notes=notes)


def _compiled_image(c):
    from physical_hook import image_prompt
    try:return c['prompt'] is not None and c['prompt'].replace('\r\n','\n').strip()==image_prompt(c['card'])
    except (ValueError,KeyError):return False


def _compiled_video(c):
    """The request is the compiler output for this card, this QC and this frame - model, prompt, parameters and media."""
    if c['request'] is None or c['qc'] is None:return None
    from physical_hook import video_spec
    from video_prompts import build
    from lesson_models import sha
    r=c['request']
    try:
        spec=video_spec(c['card'],c['qc'],c['image'])
        wanted=dict(spec['params'],duration=spec['prompt_spec']['duration'],aspect_ratio=spec['prompt_spec']['ratio'])
        return (r['model']==spec['model'] and r['items']==1 and build(spec['model'],spec['prompt_spec'],spec['media'])['prompt']==r['prompt']
                and r['params']==wanted and r['media']==sorted(spec['media']) and len(r['paths'])==1 and Path(r['paths'][0]).is_file()
                and sha(r['paths'][0])==c['qc']['image_sha256']==r['frame_sha256'])
    except (ValueError,KeyError,OSError):return False


def rules():
    """(id, source, what the lesson asks, check(ctx) -> True | False | None when the run has no bound evidence for it)."""
    def card(f):return lambda c:f(c['card'])
    def prompt(f):return lambda c:None if c['prompt'] is None else f(c['prompt'],c['card'])
    def frame(f):return lambda c:None if c['qc'] is None else f(c['qc'])
    def request(f):return lambda c:None if c['request'] is None else f(c['request'],c['card'])
    def clip(f):return lambda c:None if c['video_qc'] is None else f(c['video_qc'])
    def measured(f):return lambda c:None if c['probe'] is None else f(c['probe'],c['card'])
    def check(name):return frame(lambda q:bool(q.get('checks',{}).get(name)))
    def geometry(f):return frame(lambda q:None if q.get('geometry') is None else f(q['geometry']))
    def vcheck(name):return clip(lambda q:None if q.get('checks') is None else bool(q['checks'].get(name)))
    def model_names():
        from physical_catalog import VIDEO_MODELS
        return {v['name'] for v in VIDEO_MODELS.values()}
    def shaped(c):
        from physical_catalog import SHAPES,SYSTEMS
        s=SYSTEMS.get(c.get('system'),{})
        return '{shape}' in s.get('object','') and SHAPES.get(c.get('angle'),('\0',))[0] in c.get('object','')
    def marked(c):
        from physical_catalog import SYSTEMS
        s=SYSTEMS.get(c.get('system'),{})
        return c.get('mark') in ('STRONG','RISKY','WEAK') and c.get('mark')==s.get('mark') and bool(c.get('mark_reason')) and c.get('mark_reason')==s.get('mark_reason')
    def banked(c):
        from physical_hook import bank
        return any(h['id']==c.get('hook_id') and h['text']==c.get('hook') for h in bank(c.get('angle')))
    def timeline(p):
        spans=[(float(a),float(b)) for a,b in re.findall(r'\[(\d+(?:\.\d+)?)[-–](\d+(?:\.\d+)?)s\]',p)]
        if not spans:
            # Earlier compiler: [0s] beat → [1.8s] beat → [5.4s] hold final payoff until [6s].
            marks=[float(x) for x in re.findall(r'\[(\d+(?:\.\d+)?)s\]',p)]
            spans=list(zip(marks,marks[1:]))
        return spans
    def still_before_hold(p):
        """A beat that already rests makes the real hold longer than the lesson's 0.4-0.7 s."""
        beats=re.findall(r'(?m)^\[[\d.]+[-–][\d.]+s\] (.*)$',p)[:-1]
        return any(re.search(r'\b(rests?|holds?|stays?|remains?) (still|down|taut)\b|\bis still\b',b) for b in beats)
    def adapted(r,c):
        model=c.get('model','')
        if model.startswith('seedance'):return r['prompt'].startswith('SHOOTING SCRIPT.')
        if model.startswith('gemini'):return r['prompt'].startswith('<FIRST_FRAME>') and 'no scene cuts' in r['prompt']
        if model.startswith('kling'):return r['prompt'].startswith('Hero action')
        return None
    def handoff(f):return frame(lambda q:None if q.get('status')!='PASS' else f(q.get('video_handoff') or {}))
    hold=lambda p:any(0.4<=round(b-a,3)<=0.7 for a,b in timeline(p)[-1:])
    return [
     # --- concept: STEP 1-5 and the non-negotiable rules
     ('A1',MP+':78','хук — одна точная английская фраза, 5–15 слов',card(lambda c:5<=_words(c.get('hook',''))<=15)),
     ('A2',MP+':90','AD-FIRST: идея привязана к боли угла, а не просто красивый материал',card(lambda c:c.get('ad_first') is True and bool(c.get('metaphor')) and bool(c.get('selection_reason')))),
     ('A3',MP+':112','SHAPE-SAFE: смысловая форма объекта, не обычный куб или брусок',card(shaped)),
     ('A4',MP+':159','бюджет сложности: один объект, один инструмент, один контакт, один материал, одна камера; GREEN',
      card(lambda c:c.get('grade')=='GREEN' and all(c.get('complexity',{}).get(k)==1 for k in ('heroes','actuators','contacts','materials','cameras')) and c.get('complexity',{}).get('secondary',9)<=3)),
     ('A5',MP+':308','concept card STEP 5 заполнен целиком (объект, метод текста, зоны, конец, вторичное движение, payoff, камера, звук, модель, грейд)',
      card(lambda c:all(c.get(k) for k in CARD_FIELDS) and all(c.get('motion_contract',{}).get(k) for k in ('start','actuator','contact','vector','response','end')))),
     ('A6',MP+':31','видеомодель зафиксирована точно: название, версия, режим',card(lambda c:c.get('target_video_model') in model_names())),
     ('A7',LS+':25','длительность названа заранее, не меньше 3 секунд',card(lambda c:type(c.get('duration')) is int and c['duration']>=3)),
     ('A8',MP+':289','система помечена STRONG / RISKY / WEAK, и причина оценки записана в карточке',card(marked)),
     ('A9',MP+':104','один физически логичный способ нанесения текста',card(lambda c:bool(re.match(r'(embossed|engraved|debossed|printed|painted|inlaid|sticker|letterpress|screen-printed)\b',c.get('text_method',''))))),
     ('A10',MP+':169','protected text zone вне линии разреза, удара или деформации',card(lambda c:bool(re.search(r'above|outside',c.get('protected_zone',''))) and bool(c.get('deforming_zone')) and not re.search(r'letter|headline|label|text',c.get('deforming_zone','')))),
     ('A11',RULE4,'текст — утверждённый хук банка, ничего не придумано (LANGUAGE RULES: не выдумывать обещания)',card(banked)),
     # --- image prompt: STEP 6
     ('B0',MP+':347','отправленный промпт кадра — дословно результат компилятора каталога для этой карточки',lambda c:None if c['prompt'] is None else _compiled_image(c)),
     ('B1',MP+':353','11 секций в строгом порядке',prompt(lambda p,c:_sections(p))),
     ('B2',MP+':369','начинается с цели: photorealistic, high-end advertising key visual, vertical 9:16',prompt(lambda p,c:_section(p,'GOAL AND FORMAT').startswith('Create a photorealistic, high-end advertising key visual, vertical 9:16.'))),
     ('B3',MP+':372','точный текст в кавычках, и это единственная кавычка в промпте',prompt(lambda p,c:p.count('"'+c.get('hook','\0')+'"')==1 and p.count('"')==2)),
     ('B4',MP+':372','указаны регистр и переносы строк',prompt(lambda p,c:bool(re.search(r'centered lines?\b',_section(p,'EXACT TEXT'))) and 'capitalization' in _section(p,'EXACT TEXT'))),
     ('B5',MP+':373','ровно один способ нанесения текста назван в промпте',prompt(lambda p,c:bool(c.get('text_method')) and c['text_method'] in _section(p,'EXACT TEXT'))),
     ('B6',MP+':371','конкретная сцена: названы опора и фон, а не «tabletop scene»',prompt(lambda p,c:len(_section(p,'SCENE').split())>=15 and 'grounded tabletop scene' not in p)),
     ('B7',MP+':118','MATERIAL-TRUE: жёсткость, структура, поверхность, реакция на силу, поведение отделившихся частей',
      prompt(lambda p,c:len(re.findall(r'[.!?](?:\s|$)',_section(p,'MATERIAL REALISM')))>=5 and bool(re.search(r'\bUnder\b',_section(p,'MATERIAL REALISM'))))),
     ('B8',MP+':375','pre-action: инструмент уже в позиции с видимым зазором, объект и текст не повреждены',
      prompt(lambda p,c:bool(re.search(r'(?:centimetre|millimetres) (above|away|below)',_section(p,'PRE-ACTION MOMENT'))) and 'Nothing has touched the object yet' in p)),
     ('B9',MP+':376','ANIMATION GEOMETRY: один actuator, одна точка контакта, направление, свободное место под действие',
      prompt(lambda p,c:all(k in _section(p,'ANIMATION GEOMETRY').lower() for k in ('single actuator','single contact','one way only','clear')))),
     ('B10',MP+':377','инструмент не перекрывает надпись',prompt(lambda p,c:'covers none of the lettering' in p)),
     ('B11',MP+':384','PRESERVE: 3–6 инвариантов',prompt(lambda p,c:3<=len(re.split(r';',_section(p,'PRESERVE').split('. ')[0]))<=6)),
     ('B12',MP+':385','DO NOT: короткие предложения внутри промпта, без отдельного negative prompt',prompt(lambda p,c:2<=len(re.findall(r'\.',_section(p,'DO NOT')))<=6 and 'negative prompt' not in p.lower())),
     ('B13',MP+':386','без названий моделей в промпте',prompt(lambda p,c:not re.search(r'nano.?banana|gpt.?image|chatgpt|seedance|kling|gemini',p,re.I))),
     ('B14',MP+':370','одна сцена и один объект, без альтернатив через «or»',prompt(lambda p,c:not re.search(r'\bor\b',_section(p,'SCENE')+_section(p,'HERO OBJECT')))),
     ('B15',MP+':382','свет, линза и резкость работают на читаемость',prompt(lambda p,c:'lens' in _section(p,'COMPOSITION AND CAMERA') and 'focus' in _section(p,'COMPOSITION AND CAMERA') and len(_section(p,'LIGHTING AND COLOR').split())>=15)),
     ('B16',MP+':374','«No other text anywhere in the image.» стоит в промпте',prompt(lambda p,c:'No other text anywhere in the image.' in p)),
     ('B17',MP+':387','без API-синтаксиса и параметров в промпте',prompt(lambda p,c:not re.search(r'\bseed\b|\bcfg\b|quality:|size:|weights?:|--\w',p,re.I))),
     ('B18',MP+':39','промпт кадра на английском',prompt(lambda p,c:not CYRILLIC.search(p))),
     ('B19',MP+':388','строка рекомендуемых настроек не вставлена в промпт',prompt(lambda p,c:bool(p.strip()) and 'highest available quality' not in p)),
     # --- actual frame: STEP 7
     ('C1',MP+':438','кадр: форма и пропорции объекта',check('shape')),
     ('C2',MP+':439','кадр: материал физически правдоподобен',check('material')),
     ('C3',MP+':440','кадр: текст точный, читаемый, стабильный',check('exact_readable_hook')),
     ('C4',MP+':441','кадр: один способ нанесения текста',check('one_text_method')),
     ('C5',MP+':443','кадр: модель поймёт одну точку контакта',check('contact_geometry')),
     ('C6',MP+':444','кадр: инструмент совпадает с заявленным вектором',check('tool_vector')),
     ('C7',MP+':445','кадр: protected text zone отделена от зоны деформации',check('protected_text')),
     ('C8',MP+':446','кадр: конечное состояние следует из видимой механики',check('reachable_end')),
     ('C9',MP+':448','кадр: один непрерывный объект',check('object_continuity')),
     ('C10',MP+':449','кадр: есть свободное место для движения',check('space_for_action')),
     ('C11',MP+':450','кадр: зона будущего контакта видна',check('contact_visible')),
     ('C12',MP+':447','кадр: не больше трёх крупных вторичных элементов',check('secondary_count')),
     ('C13',MP+':452','кадр: нет лишнего текста',check('no_extra_text')),
     ('C14',MP+':132','кадр: объект цел, контакта ещё нет или он без деформации',geometry(lambda g:g['object_intact'] is True and g['actuator_state'] in ('clear_gap','touching'))),
     ('C15',MP+':333','кадр: инструмент выровнен по единственному вектору действия',geometry(lambda g:g['vector_direction']!='unclear' and g['vector_tilt'] in ('none','slight'))),
     ('C16',MP+':464','в видео уходит только кадр с QC PASS; RED-кадр не переводится в видео',frame(lambda q:q.get('status')=='PASS' and q.get('grade')!='RED')),
     ('C17',MP+':164','кадр: одна видимая точка контакта на пустой зоне, инструмент — задуманный',geometry(lambda g:g.get('contact_count')=='one' and g.get('contact_zone')=='blank' and g.get('actuator_kind') not in ('other','none',None))),
     ('C18',MP+':94','кадр: объект, надпись и будущее действие читаются за секунду',geometry(lambda g:g.get('reads_in_one_second') is True)),
     ('C19',MP+':452','кадр: нет лишних рук, инструментов и объектов',geometry(lambda g:g.get('no_extra_objects') is True)),
     ('C20',MP+':459','QC выдан в форме урока: 2–4 якоря KEEP, не больше двух RISK, blocking отдельно от cosmetic',
      frame(lambda q:2<=len(q.get('keep',[]))<=4 and len(q.get('risk',[]))<=2 and isinstance(q.get('blocking'),list) and isinstance(q.get('cosmetic'),list))),
     ('C22',MP+':103','кадр: OCR читает хук слово в слово — независимо от vision-критика',frame(lambda q:None if not q.get('ocr') else q['ocr'].get('status')=='pass')),
     ('C21',MP+':466','после PASS сразу выдан видеопромпт для зафиксированной модели',handoff(lambda h:bool(h.get('prompt')) and bool(h.get('model')))),
     # --- video prompt: STEP 8
     ('D0',MP+':472','видеозапрос — дословно результат компилятора для этой карточки, этого QC и этого кадра',_compiled_video),
     ('D1',MP+':486','кадр назначен точным первым кадром, а не свободным референсом',request(lambda r,c:'start_image' in r['media'] and 'exact first frame' in r['prompt'])),
     ('D2',MP+':487','selective lock: 3–6 наблюдаемых инвариантов, деформируемая зона и инструмент не заморожены',
      request(lambda r,c:any(3<=len(m.split(', '))<=6 and not re.search(r'\b(blade|knife|scraper|stamp|probe|platen|wedge|hook|tool)\b',m)
                             for m in re.findall(r'(?m)^Keep unchanged from the first frame: (.*)\.$',r['prompt'])) and 'changes shape' in r['prompt'])),
     ('D3',MP+':488','длительность и 9:16 названы в промпте и совпадают с параметрами запроса и с карточкой',
      request(lambda r,c:bool(re.search(r'\b'+re.escape(str(r['params'].get('duration')))+r' seconds\b',r['prompt'])) and '9:16' in r['prompt'] and r['params'].get('aspect_ratio')=='9:16'
              and r['params'].get('duration')==c.get('duration'))),
     ('D4',MP+':489','один непрерывный план без склеек',request(lambda r,c:bool(re.search(r'one continuous shot|single continuous shot',r['prompt'])))),
     ('D5',MP+':490','таймлайн причинных фаз с таймкодами: от нуля до конца ролика, без разрывов',
      request(lambda r,c:len(timeline(r['prompt']))>=4 and timeline(r['prompt'])[0][0]==0 and timeline(r['prompt'])[-1][1]==r['params'].get('duration')
              and all(a[1]==b[0] for a,b in zip(timeline(r['prompt']),timeline(r['prompt'])[1:])))),
     ('D6',MP+':509','AD HOOK RHYTHM: движение уже в первые 0,3–0,8 с',request(lambda r,c:bool(re.search(r'first half second|within 0\.[3-8] seconds',r['prompt'])))),
     ('D7',MP+':495','один финальный hold 0,4–0,7 с; до него ни одна фаза не стоит на месте',request(lambda r,c:hold(r['prompt']) and bool(re.search(r'Final hold|hold final payoff',r['prompt'])) and not still_before_hold(r['prompt']))),
     ('D8',MP+':496','force geometry: направление, скорость и амплитуда силы',request(lambda r,c:bool(re.search(r'(?m)^Force: .*(speed).*(travel)',r['prompt'])))),
     ('D9',MP+':497','material physics: как именно ведёт себя материал',request(lambda r,c:bool(re.search(r'(?m)^Material: \S+(?: \S+){12,}',r['prompt'])))),
     ('D10',MP+':499','text behavior: текст точный и стабильный, зона текста не деформируется',request(lambda r,c:'"'+c.get('hook','\0')+'"' in r['prompt'] and bool(re.search(r'(?m)^Lettering: ',r['prompt'])))),
     ('D11',MP+':500','камера: ровно одно движение либо locked',request(lambda r,c:len(re.findall(r'(?m)^Camera: ',r['prompt']))==1)),
     ('D12',MP+':501','непрерывность света и цвета',request(lambda r,c:bool(re.search(r'[Ll]ighting, colou?r and background (stay constant|continuous)',r['prompt'])))),
     ('D13',MP+':502','звук: синхронный ASMR, без голоса и музыки',request(lambda r,c:bool(re.search(r'Sound: [^\n]*(ASMR|synchronized)[^\n]*no voice, no music',r['prompt'])))),
     ('D14',MP+':503','3–6 коротких запретов, без длинного negative list',request(lambda r,c:3<=len(re.findall(r'(?m)\bDo not [a-z]',r['prompt']))<=6)),
     ('D15',MP+':474','не пересказывает кадр: нет блоков описания внешности',request(lambda r,c:not re.search(r'(?m)^(SUBJECT|SCENE|STYLE|FRAMING|LIGHTING): ',r['prompt']))),
     ('D16',MP+':39','видеопромпт на грамотном английском: без кириллицы и сломанных шаблонных фраз',
      request(lambda r,c:not CYRILLIC.search(r['prompt']) and not re.search(r'Immediately start one\b|Do not no\b|Do not (text|duplicate|topology|background|cuts)\b',r['prompt']))),
     ('D17',MP+':513','адаптация под модель: Seedance — shooting script (513), Kling — действие первой фразой (522), Gemini — <FIRST_FRAME> и no scene cuts (529)',request(adapted)),
     ('D18',MP+':563','один видеопромпт, без альтернативных версий',request(lambda r,c:r['items']==1)),
     ('D19',LS+':20','ролик заказан со звуком',request(lambda r,c:r['params'].get('generate_audio') is True)),
     ('D20',MP+':498','topology continuity: ничего не телепортируется и не проходит сквозь себя',request(lambda r,c:bool(re.search(r'nothing teleports|cannot teleport|passes? through itself',r['prompt'])))),
     ('D21',MP+':548','выдача видеоэтапа: MODEL, MODE, DURATION, ASPECT, AUDIO, VOICEOVER и одна строка WATCH FOR по-русски',
      handoff(lambda h:set(h.get('header',{}))=={'MODEL','MODE','DURATION','ASPECT','AUDIO','VOICEOVER'} and h['header']['VOICEOVER']=='OFF' and bool(CYRILLIC.search(h.get('watch_for',''))))),
     ('D22',MP+':514','медиа и возможности модели не выдуманы: схема модели снята, кадр привязан её полем',handoff(lambda h:h.get('ready_to_send') is True)),
     # --- finished video: STEP 9
     ('E1',MP+':108','ролик: хук точный и читаемый во всех кадрах',vcheck('hook_exact_all_frames')),
     ('E2',MP+':509','ролик: движение есть уже в начале',vcheck('early_motion')),
     ('E3',MP+':165','ролик: один вектор силы',vcheck('one_vector')),
     ('E4',MP+':169','ролик: зона текста не задета разрушением',vcheck('text_zone_untouched')),
     ('E5',MP+':319','ролик: достигнуто задуманное конечное состояние',vcheck('end_state_reached')),
     ('E6',MP+':149','ролик: чистый финальный hold',vcheck('final_hold')),
     ('E7',MP+':72','ролик: один план, без склеек',vcheck('single_shot')),
     ('E8',MP+':114','ролик: без лишних рук, инструментов, дублей объекта',vcheck('no_extra_objects')),
     ('E9',MP+':571','ролик: критик не назвал ни одной причины дефекта',clip(lambda q:q.get('status')=='PASS' and not q.get('blocking'))),
     ('E12',MP+':499','ролик: OCR читает хук на первом и на последнем кадре',clip(lambda q:None if not q.get('ocr') else all(q['ocr'][k].get('status')=='pass' for k in ('first','last')))),
     ('E10',LS+':25','ролик: фактическая длительность равна заказанной',measured(lambda p,c:type(c.get('duration')) is int and abs(p['duration']-c['duration'])<=0.5)),
     ('E11',LS+':20','ролик: звуковая дорожка есть в файле',measured(lambda p,c:p['audio'] is True)),
    ]


def audit(card,prompt=None,image=None,qc=None,request=None,video_qc=None,video=None,batch_dir=None):
    """batch_dir: the folder of the batch.json given as `request`; its media.json ties the video to that request."""
    ctx=_bind(card,prompt,image,qc,request,video_qc,video,batch_dir)
    rows=[]
    for rule,source,title,check in rules():
        try:value=check(ctx)
        except (KeyError,TypeError,ValueError,IndexError):value=False
        rows.append(dict(id=rule,source=source,rule=title,status='pass' if value is True else 'no_evidence' if value is None else 'fail'))
    passed=sum(r['status']=='pass' for r in rows)
    count=lambda ids:dict(passed=sum(r['status']=='pass' for r in rows if r['id'][0] in ids),total=sum(r['id'][0] in ids for r in rows))
    names=dict(A='концепт',B='промпт кадра',C='кадр',D='видеопромпт',E='ролик')
    return dict(score=round(100*passed/len(rows),2),passed=passed,total=len(rows),
                stages={names[k]:count(k) for k in 'ABCDE'},
                layers=dict(structure=count('ABD'),frame=count('C'),clip=count('E')),
                failed=[r for r in rows if r['status']=='fail'],no_evidence=[r for r in rows if r['status']=='no_evidence'],rows=rows,
                binding=ctx['notes'],
                note='score = rules passed / all rules of this scale; a rule with no bound evidence is not passed. '
                     'structure: the requests are the catalog compiler output and name the elements the lesson lists; '
                     'frame and clip: a vision critic inspected the actual pixels. Not a measure of creative quality.')
