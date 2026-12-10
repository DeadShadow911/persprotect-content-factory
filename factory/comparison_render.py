"""Local exact-copy Chromium overlay and bound artifacts; no image generation."""
from base64 import b64encode
from copy import deepcopy
import html
import json
from contextlib import contextmanager
from pathlib import Path
import shutil
import uuid

from core import read_json, write_json, load_registry, state_lock, now_iso
from provider_request import file_sha, digest
import comparisons as C
import static_edit_pixels as PX

# 02.11.2026: at 46 px a word without descenders (Before, After) measures 11 px on a 360 px phone, below min_letter_px 12.
ROLE_FONT_PX=52
RATIOS = {'4:5': (1080, 1350), '9:16': (1080, 1920)}


def fonts():
    return {name:dict(path=C.ROOT/'assets/fonts'/name, sha256=file_sha(C.ROOT/'assets/fonts'/name))
            for name in ('Geist-SemiBold.ttf','Geist-Bold.ttf')}


def layout(item, size=None, measured=None, plate_size=None):
    w,h = size or RATIOS[item['ratio']]; scale=w/1080
    route=item.get('route','overlay'); four=item['ratio']=='4:5'
    def box(x,y,bw,bh): return [round(x*scale),round(y*scale),round(bw*scale),round(bh*scale)]
    photo=[0,0,w,w*plate_size[1]/plate_size[0] if route=='overlay' and plate_size else h]
    if route=='overlay' and item.get('comparison_plate',{}).get('ratio')=='4:5' and not four:
        ph=w*plate_size[1]/plate_size[0] if plate_size else w*1.25
        photo=[0,(h-ph)/2,w,ph]
    top=0 if four else 240*scale
    regions={'headline':box(54,top/scale+30,972,240 if four else 270),
             'left_label':box(100,326 if four else 596,340,75),
             'right_label':box(640,326 if four else 596,340,75),
             'cta':box(100,1200 if four else 1420,880,106)}
    safe=[.04*w,0,.92*w,h] if route=='overlay' else ([.1484375*w,0,.703125*w,h] if four else [.04*w,240*scale,.92*w,1344*scale])
    geo=dict(size=[w,h],safe=safe,photo=photo,roles=[dict(r,box=regions[r['role']]) for r in C.roles(item['effective_snapshot'])],
             divider=box(537,300 if four else 570,6,(1350 if four else 1920)-(300 if four else 570)),
             actions=[box(216,620 if not four else 450,291,400),box(572,620 if not four else 450,291,400)])
    if measured:
        geo['roles']=deepcopy(measured['roles']); geo['divider']=measured['divider']; geo['photo']=measured['photo']
    return geo


def html_document(item, plate):
    geo=layout(item,plate_size=PX.read(plate)[:2]);w,h=geo['size'];s=w/1080
    four=item['ratio']=='4:5';p=C.catalogue()['headline_layout'];theme=item['effective_snapshot']['comparison']['theme']
    band,ink=('#16181B','#FFFFFF') if theme=='dark' else ('#FBFCFD','#16181B')
    faces=''.join("@font-face{font-family:Geist;src:url(data:font/ttf;base64,"+
                  b64encode(f['path'].read_bytes()).decode('ascii')+") format('truetype');font-weight:"+str(weight)+";}"
                  for (_,f),weight in zip(fonts().items(),(600,700)))
    py,ph=geo['photo'][1],geo['photo'][3]
    encoded=b64encode(Path(plate).read_bytes()).decode('ascii')
    css=f"""*{{box-sizing:border-box}}html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden;background:{band};font-family:Geist}}
    .photo{{position:absolute;left:0;top:{py}px;width:{w}px;height:auto}}
    .role{{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center}}
    .band{{left:0;top:{0 if four else 240*s}px;width:{w}px;padding:{30*s}px {54*s}px;background:{band};color:{ink}}}
    .band span{{font-weight:700;line-height:1.08;letter-spacing:-.01em}}
    .chip{{font-weight:600;font-size:{ROLE_FONT_PX*s}px;line-height:1;padding:{16*s}px {28*s}px;border-radius:999px;white-space:nowrap;transform:translateX(-50%)}}
    .left_label{{left:25%;background:rgba(22,24,27,.86);color:#fff}}
    .right_label{{left:75%;background:#16AAD2;color:#16181B}}
    .cta{{left:50%;top:{h-150*s if four else 1420*s}px;transform:translateX(-50%);background:#16AAD2;color:#16181B;font-weight:600;font-size:{ROLE_FONT_PX*s}px;line-height:1;padding:{30*s}px {56*s}px;border-radius:999px;white-space:nowrap;box-shadow:0 6px 24px rgba(0,0,0,.28)}}
    .divider{{position:absolute;left:{w/2-3*s}px;width:{6*s}px;background:#fff;box-shadow:0 0 0 1px rgba(0,0,0,.28)}}
    body.mask{{background:#000}}body.mask .photo,body.mask .divider{{visibility:hidden}}
    body.mask .role{{background:transparent;color:white;box-shadow:none}}
    body.textless .role,body.textless .divider{{visibility:hidden}}
    """
    chunks=[]
    for r in C.roles(item['effective_snapshot']):
        kind='band' if r['role']=='headline' else 'cta' if r['role']=='cta' else 'chip'
        chunks.append('<div class="role '+kind+' '+r['role']+'" data-role="'+r['role']+'"><span>'+html.escape(r['text'])+'</span></div>')
    config=dict(maxFont=p['max_font_px'][item['ratio']]*s,minFont=p['min_font_px']*s,metaTop=0 if four else 240*s,
                maxHeight=p['max_height_px'][item['ratio']]*s,scale=s,photoBottom=py+ph,photoTop=py)
    script="""
    const cfg=CONFIG;
    const box=e=>{const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height]};
    window.fit=()=>{const b=document.querySelector('.band');let fits=true;
      if(b){const span=b.firstChild;fits=false;
        for(let f=cfg.maxFont;f>=cfg.minFont-.001;f-=cfg.scale){span.style.fontSize=f+'px';
          if(b.getBoundingClientRect().height<=cfg.maxHeight+.01 && span.scrollWidth<=b.clientWidth-108*cfg.scale+.01){fits=true;break;}}
      }
      const bottom=b?b.getBoundingClientRect().bottom:cfg.photoTop;
      const d=document.querySelector('.divider');d.style.top=Math.max(bottom,cfg.photoTop)+'px';d.style.height=Math.max(0,cfg.photoBottom-Math.max(bottom,cfg.photoTop))+'px';
      document.querySelectorAll('.chip').forEach(e=>e.style.top=(Math.max(bottom,cfg.metaTop)+26*cfg.scale)+'px');
      window.headlineFits=fits;return fits;
    };
    window.measure=()=>({fonts_loaded:document.fonts.check('700 84px Geist')&&document.fonts.check('600 52px Geist'),
      headline_fits:window.headlineFits,photo:box(document.querySelector('.photo')),divider:box(document.querySelector('.divider')),
      roles:Array.from(document.querySelectorAll('.role')).map(e=>{
        const span=e.firstChild,b=box(e),t=box(span),style=getComputedStyle(span),range=document.createRange();range.selectNodeContents(span);
        const lines=Array.from(range.getClientRects()).map(r=>[r.x,r.y,r.width,r.height]);
        return {role:e.dataset.role,text:span.textContent,box:t,panel_box:b,lines,font_family:style.fontFamily,font_px:parseFloat(style.fontSize),
          overflow:t[0]<b[0]||t[0]+t[2]>b[0]+b[2]+.1||t[1]<b[1]||t[1]+t[3]>b[1]+b[3]+.1||span.scrollWidth>span.clientWidth+.1};
      })});
    Promise.all([document.fonts.load('700 84px Geist'),document.fonts.load('600 52px Geist')])
      .then(()=>document.fonts.ready).then(()=>{window.fit();document.body.dataset.ready='1'});
    """.replace('CONFIG',json.dumps(config))
    return '<!doctype html><meta charset="utf-8"><style>'+faces+css+'</style>'+f'<img class="photo" src="data:image/png;base64,{encoded}"><div class="divider"></div>'+''.join(chunks)+'<script>'+script+'</script>'


def contained(path, bdir):
    path = Path(path).resolve(); bdir = Path(bdir).resolve()
    if not path.is_relative_to(bdir) or not path.is_file():
        raise ValueError('comparison artifact outside batch or missing')
    return path


def source_plate(item, batch, bdir, state, folder):
    reuse = item.get('comparison_plate')
    if reuse:
        from lessons_static import approved_source
        from comparison_qa import gate
        parent, rec, _, _ = approved_source(reuse['id'], bdir.parent, state)
        source_dir = Path(reuse['batch']); gate(parent, source_dir)
        if C.spec_hash(parent) != reuse['spec_sha256']:
            raise ValueError('Подложка: контракт источника изменён')
        path = contained(reuse['path'], source_dir)
        if file_sha(path) != reuse['sha256']:
            raise ValueError('Подложка: SHA изменён')
        return path, dict(reuse, origin='approved_plate_reuse')
    previous = read_json(folder / 'render.json', {})
    if previous:
        path = contained(bdir / previous['plate'], bdir)
        if file_sha(path) != previous['plate_sha256'] or previous['spec_sha256'] != C.spec_hash(item):
            raise ValueError('Подложка или спецификация изменена после рендера')
        return path, previous['source']
    import jobs as J
    from outputs import bound_artifact
    registry = load_registry(state); rec = registry['items'].get(item['id'], {})
    journal = J.load_jobs(bdir, batch)
    path, sha = bound_artifact(batch, bdir, rec, journal['jobs'].get(str(item['index']), {}), read_json(bdir / 'results.json'))
    return path, dict(origin='generator', job_id=rec['job_id'], sha256=sha, path=str(path.relative_to(bdir)))


def materialize(item, batch, bdir, state, final):
    """Record the local derived PNG under a new job, retaining the source in render.json."""
    import jobs as J
    from imagecheck import verify_image
    with state_lock(Path(state)):
        registry = load_registry(Path(state)); journal = J.load_jobs(bdir, batch)
        rows = read_json(bdir / 'results.json', [])
        previous = registry['items'].get(item['id'], {})
        sha = file_sha(final); rel = final.relative_to(bdir).as_posix()
        if (previous.get('native_sha256') == sha and previous.get('comparison_render_spec') == C.spec_hash(item)):
            return  # idempotent rerender does not invalidate an unchanged decision
        job = str(uuid.uuid4()); stamp = now_iso()
        info = dict(index=item['index'], job_id=job, status='completed', url='external://comparison/' + sha,
                    error=None, native_path=rel, native_sha256=sha, executor='comparison_overlay', updated_at=stamp)
        old_job = deepcopy(journal['jobs'].get(str(item['index']), {}))
        journal['jobs'][str(item['index'])] = dict(info, attempts=[dict(id=None, at=stamp, outcome='completed', job_id=job)],
                                                 source_job=old_job, submitted_at=stamp)
        J.save_jobs(bdir, journal, {i['index'] for i in batch['items']})
        rows = [r for r in rows if r['index'] != item['index']] + [info]
        write_json(bdir / 'results.json', sorted(rows, key=lambda r: r['index']))
        registry['items'][item['id']] = dict(item, **{k: v for k, v in info.items() if k != 'index'}, batch_id=batch['batch_id'],
            local_path=rel, artifact_binding=dict(job=job, path=rel, sha256=sha, origin='comparison_overlay', at=stamp),
            image=dict(verified=True, check='png-full', ratio_ok=True), verdict=None, verdict_job=None,
            comparison_render_spec=C.spec_hash(item), history=previous.get('history', []) + ([previous] if previous else []))
        if not verify_image(final)['ok']: raise ValueError('Invalid final PNG')
        write_json(Path(state) / 'registry.json', registry)


def render_batch(batch, state, rasterizer=None):
    from prompt_builder import load_presets
    bdir, state = Path(batch).resolve(), Path(state).resolve()
    manifest = read_json(bdir / 'batch.json')
    if manifest.get('mode') != 'comparison': raise ValueError('Нужен comparison batch')
    C.verify_batch(manifest, state, sending=False)
    result = {}
    def run(browser):
        for item in manifest['items']:
            folder = bdir / 'comparison' / item['id']; folder.mkdir(parents=True, exist_ok=True)
            original, source = source_plate(item, manifest, bdir, state, folder)
            plate = folder / 'plate.png'
            if original.resolve() != plate.resolve(): shutil.copyfile(original, plate)
            size = PX.read(plate)[:2]
            rw, rh = map(int, item['ratio'].split(':'))
            expected_ratio = item.get('comparison_plate', {}).get('ratio', item['ratio'])
            rw,rh=map(int,expected_ratio.split(':'))
            if min(size) < 360 or abs(size[0]/size[1]-rw/rh) > .003:
                raise ValueError('Подложка должна иметь заданную пропорцию и ширину не меньше 360 px; растягивать нельзя')
            geo = layout(item, size if item['route']=='generated' else None, plate_size=size); final = bdir / 'img' / (item['id'] + '.png'); final.parent.mkdir(parents=True, exist_ok=True)
            mask = folder / 'mask.png'; doc = html_document(item, plate)
            (folder / 'overlay.html').write_text(doc, encoding='utf-8')
            if item['route'] == 'overlay':
                if rasterizer:
                    measured = rasterizer(item, plate, final, mask, doc)
                else:
                    page = browser.new_page()
                    try:
                        page.set_viewport_size(dict(width=geo['size'][0], height=geo['size'][1])); page.set_content(doc)
                        page.wait_for_function("document.body.dataset.ready==='1'")
                        measured = page.evaluate('()=>window.measure()')
                        if not measured['fonts_loaded']: raise ValueError('Geist fonts unavailable')
                        if not measured['headline_fits']:
                            from prompt_builder import load_presets
                            alternatives=C.hooks(load_presets(),item['angle'],[item['ratio']])
                            raise ValueError('headline_does_not_fit: '+ '; '.join(h['id']+': '+h['text'] for h in sorted(alternatives,key=lambda h:len(h['text']))[:3]))
                        page.screenshot(path=str(final))
                        page.evaluate('()=>document.body.classList.add("mask")')
                        page.screenshot(path=str(mask))
                        page.evaluate("()=>{document.body.classList.remove('mask');document.body.classList.add('textless')}")
                        page.screenshot(path=str(folder/'textless.png'))
                    finally: page.close()
                textless = folder / 'textless.png'
                if rasterizer: shutil.copyfile(final, textless)
                geo=layout(item,measured=measured,plate_size=size)
                mask_valid = True
            else:
                # Generated copy is never replaced by the local overlay. Only letters are masked for blind viewing.
                shutil.copyfile(plate, final); measured = None
                from comparison_qa import generated_mask
                textless, mask_valid = generated_mask(item, final, folder)
            evidence = dict(spec_sha256=C.spec_hash(item), final=final.relative_to(bdir).as_posix(), media_sha256=file_sha(final),
                            plate=plate.relative_to(bdir).as_posix(), plate_sha256=file_sha(plate), source=source,
                            textless=textless.relative_to(bdir).as_posix(), textless_sha256=file_sha(textless),
                            mask=mask.relative_to(bdir).as_posix() if mask.is_file() else None,
                            mask_sha256=file_sha(mask) if mask.is_file() else None, mask_valid=mask_valid,
                            layout=geo, measured=measured, fonts={k:v['sha256'] for k,v in fonts().items()}, injected=rasterizer is not None)
            write_json(folder / 'render.json', evidence)
            if item['route'] == 'overlay': materialize(item, manifest, bdir, state, final)
            result[item['id']] = evidence
        return result
    with state_lock(bdir):
        if rasterizer or manifest['route'] == 'generated': return run(None)
        with chromium(bdir) as browser: return run(browser)


@contextmanager
def chromium(bdir):
    """The factory's one browser path, the same as anim and wall-text."""
    from anim_render import ChromiumStates
    with ChromiumStates(bdir, check_music=False) as states:
        yield states.browser


def album(batch):
    bdir = Path(batch); manifest = read_json(bdir / 'batch.json'); rows = []
    for item in manifest['items']:
        folder = bdir / 'comparison' / item['id']; e = read_json(folder / 'render.json', {})
        q = read_json(folder / 'qa.json', {})
        if e:
            try:
                from comparison_qa import binding
                binding(item, bdir, e)
            except (ValueError, KeyError, OSError):
                q = dict(status='UNVERIFIED: stale artifacts')
        rows.append(dict(id=item['id'], png=str(bdir / e['final']) if e else None,
                         textless=str(bdir / e['textless']) if e else None, status=q.get('status', 'UNVERIFIED')))
    markup = ''.join('<figure><img width="360" src="' + html.escape(str(Path(r['png']).relative_to(bdir))) + '"><figcaption>' +
                     html.escape(r['id'] + ' · ' + r['status']) + '</figcaption></figure>' for r in rows if r['png'])
    page = bdir / 'comparison-album.html'
    page.write_text('<!doctype html><meta charset="utf-8"><title>Comparison</title>' + markup, encoding='utf-8')
    return dict(album=str(page), items=rows)
