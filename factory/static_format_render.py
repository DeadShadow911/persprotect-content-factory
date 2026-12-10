"""Hybrid format HTML and measured still QA, using the anim still Chromium engine."""
from collections import Counter
from copy import deepcopy
import base64
import contextlib
import html
import json
from pathlib import Path
import re
import unicodedata

from core import HERE, read_json, write_json, state_lock
from anim_compile import RATIOS, file_hash
from static_format_plan import digest, validate, zones
import static_formats as S
import static_format_skins as SK

BASE_CSS = r'''
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden}
body{background:#f4f6f8;color:#16181b;font-family:FormatFont;background-image:radial-gradient(ellipse at 80% 80%,#cde6ed,transparent 60%)}
.plate{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.split-blur{display:none;left:50%;width:50%;object-position:right;filter:blur(16px);clip-path:inset(0)}
.text,.cta,.decoration,.tile,.wordmark{position:absolute}
.text{padding:2%;display:flex;flex-direction:column;gap:.5em;background:#fff;color:#16181b;border-radius:18px}
.role{margin:0;overflow-wrap:normal;word-break:normal;white-space:pre-wrap;line-height:1.1;flex-shrink:0}
.hook{font-weight:700;font-size:1em}.body{font-size:.56em;line-height:1.28}.cta{display:flex;align-items:center;justify-content:center;background:var(--accent);color:#071c24;border-radius:999px;padding:1%;font-weight:700;line-height:1.12;text-align:center}
.wordmark{left:7%;top:2.2%;font:700 22px BrandFont,FormatFont;letter-spacing:.02em;background:#fff;color:#16181b;padding:5px 14px;border-radius:99px}
.tile-copy{position:absolute;left:3%;right:3%;bottom:4%;background:#fff;color:#16181b;padding:3%;border-radius:8px}
.decoration{pointer-events:none}.tile{border:3px solid #ffffffcc;border-radius:14px;background:#ffffff33;box-shadow:0 6px 15px #0002}
[data-layout="side_column"] .text{border-radius:0;border-left:8px solid var(--accent)}
[data-layout="top_headline"] .text{background:linear-gradient(#fffffffa,#ffffffe8);color:#16181b;border-radius:0;text-align:center}
[data-layout="bottom_band"] .text{border-radius:0;background:#16181bf2;color:white;border-top:10px solid var(--accent)}
[data-layout="center_overlay"] .text{background:#101921cc;color:white;text-align:center}
[data-layout="title_card"] .text{box-shadow:0 18px 60px #0004;border:2px solid #fff}
[data-layout="highlight_strips"] .text{background:transparent;border-radius:0}.hook mark{color:#16181b;background:#ffe18d;padding:0 .12em;box-decoration-break:clone;-webkit-box-decoration-break:clone}
[data-layout="highlight_strips"] .body{background:#fff;color:#16181b;padding:.35em .5em;border-radius:10px;align-self:flex-start}
[data-layout="magazine_cover"] .text{background:#fff9;border-radius:0;border-top:8px double currentColor;border-bottom:2px solid currentColor}
[data-layout="notes_frame"] .text{background:repeating-linear-gradient(#fff,#fff 47px,#e3e8eb 48px);color:#16181b;border:3px solid #8a949b;border-top:24px solid #d7e0e5;border-radius:12px}
[data-layout="editorial_split"] .text{background:#fff;border-radius:0;border-left:2px solid #16181b;padding-left:3%}
[data-layout="letter"] .text{border-radius:0;box-shadow:6px 10px 20px #0003;background:#fff9ec}
[data-layout="timeline_list"] .text{border-left:12px solid var(--accent);padding-left:4%;border-radius:0}
[data-layout="day_list"] .body{padding:.45em;background:#e9f1f4;color:#16181b;border-left:6px solid var(--accent)}
[data-layout="two_column_compare"] .text{border-radius:0;border-top:9px solid var(--accent)}
[data-layout="two_column_compare"] .body{columns:2;column-gap:1.3em;column-rule:2px solid #a6bac0}
[data-layout="held_sign"] .text{border:9px solid #bda578;border-radius:0;transform:perspective(1400px) rotateY(-3deg);background:#fff7e2}
[data-layout="inset_card"] .text{border:5px solid white;box-shadow:0 12px 30px #0005;border-radius:28px}
[data-layout="circle_quiz"] .text{border-radius:35px;border-top:10px solid var(--accent)}
[data-family="phone"] .text,[data-family="app_phone"] .text{border:18px solid #1b2226;border-radius:55px;box-shadow:10px 18px 30px #0004}
[data-family="phone"] .body,[data-family="chat"] .body,[data-family="assistant_chat"] .body,[data-family="sms"] .body{background:#daeff4;color:#16181b;border-radius:28px 28px 28px 0;padding:.5em}
[data-family="receipt"] .text{border-radius:0;background:#fffef4;color:#16181b;border-top:3px dashed #16181b;border-bottom:3px dashed #16181b;box-shadow:5px 10px 15px #0003}
[data-family="receipt"] .body{border-top:2px dashed #16181b;padding-top:.5em}
[data-family="search"] .text{border-radius:42px;border:4px solid #afc2c9;border-top:38px solid #dce7eb}
[data-family="social"] .text{border:2px solid #d1dae0;border-radius:28px;border-top:40px solid #eff3f5}
[data-family="report"] .body,[data-family="dossier"] .body{border:2px solid #ccd8df;padding:.6em;background:repeating-linear-gradient(#fff,#fff 45px,#eef3f5 46px);color:#16181b}
[data-family="meme"] .text{background:#000a;color:white;text-align:center;text-shadow:0 2px 8px #0009}
[data-family="poster"] .text{background:linear-gradient(#062837e8,#0e151de8);color:white;border-top:8px solid #16aad2}
[data-family="diagram"]{background:#082c49;color:white}[data-family="diagram"] .text{background:#0f3b58;color:white}
[data-family="diagram"] .decoration{background:#5faac2;clip-path:polygon(50% 0,100% 100%,0 100%);opacity:.5}
[data-family="comic"] .tile{border:6px solid #171717;border-radius:0}
[data-family="grid"] .tile:nth-child(2n){background:#d9edf04d}
[data-family="sticky"] .text{background:#fff39c;color:#16181b;transform:rotate(-2deg);box-shadow:8px 10px 18px #0003}
[data-family="checklist"] .body{border-left:18px double var(--accent);padding-left:.65em}
[data-family="process"] .body{border-bottom:6px dotted var(--accent);padding-bottom:.5em}
[data-family="funnel_frame"] .text{border:12px solid #182e3b;border-radius:18px}
[data-family="comparison"] .body{background:linear-gradient(90deg,#e7edf1 49%,#c9e8f0 49%);color:#16181b;padding:.5em}
[data-family="rating"] .body{border:5px solid var(--accent);border-radius:18px;padding:.6em;background:#e5f6f3;color:#16181b;text-align:center}
[data-family="badge"] .body{border:9px double var(--accent);border-radius:50px;padding:.7em;text-align:center;background:#fff4c8;color:#16181b}
[data-render="bw_photo"] .plate{filter:grayscale(1)}[data-render="sepia_print"] .plate{filter:sepia(.9)}
[data-render="duotone"]{background:#12384a;color:#fff}[data-render="duotone"] .text{background:#bfe1dc;color:#12384a}
[data-render="paper_cut"] .text{box-shadow:12px 14px 0 #0003;border:5px solid #f5f0df;border-radius:0;background:#faf2da;color:#16181b}
[data-render="line_sketch"] .text{border:4px solid #20242a;border-radius:2px;box-shadow:6px 6px 0 #20242a}
[data-render="engraving"]{background:repeating-linear-gradient(45deg,#e1dac8,#e1dac8 3px,#f7f1e7 4px)}
[data-render="cartoon_3d"] .text{border:9px solid white;box-shadow:inset 0 -10px 0 #d4e1e7,10px 14px 25px #0004;border-radius:50px}
[data-render="low_poly_3d"] .text{border-radius:0;background:linear-gradient(140deg,#e8f6ff 49%,#c8e2ef 50%);color:#16181b;border:5px solid white}
[data-render="pop_collage"]{background:#efd657;background-image:radial-gradient(#0e2436 1px,transparent 2px);background-size:12px 12px}
[data-render="pop_collage"] .text{box-shadow:12px 12px #141c26;border:5px solid #141c26;border-radius:0}
[data-render="semi_real_illustration"] .text{background:#f9e4d4;color:#16181b;border:4px solid #935e4b;box-shadow:0 15px 40px #97634144}
[data-render="surreal_symbol"] .text{background:linear-gradient(160deg,#e8e6ff,#c2eceb);color:#16181b;border-radius:50% 10% 10% 10%;padding-top:8%}
[data-render="sepia_print"] .text{background:#f2e4c7;color:#49341e;border:4px double #7b623f;border-radius:0}
[data-render="bw_photo"] .text{background:#eeeeee;color:#101010;border:4px solid #111;border-radius:0}
'''

# DOM-based fitting is evidence, not a Python estimate of how a font wraps.
FIT_SCRIPT = r'''
window.formatMeasure=async()=>{
 // Scroll overflow is measured on the fixed-size boxes only: an inline/auto .role line reports glyph ink (descenders) as
 // scroll overflow while its parent box still contains it (Claude, live Chromium 09.10.2026). .role keeps lines/outside checks.
 await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()));
 const lines=e=>{const r=document.createRange();r.selectNodeContents(e);return new Set([...r.getClientRects()].filter(x=>x.width>0).map(x=>Math.round(x.y))).size};
 const fits=e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1&&[...e.querySelectorAll('[data-lines]')].every(x=>lines(x)<=Number(x.dataset.lines));
 const boxes=[...document.querySelectorAll('.text,.cta')];
 for(const e of boxes){let size=Number(e.dataset.max);for(;size>=Number(e.dataset.min);size--){e.style.fontSize=size+'px';if(fits(e))break}}
 const elements=[...document.querySelectorAll('.text,.cta,.role,.wordmark')].map(e=>{const r=e.getBoundingClientRect();return {role:e.dataset.role||e.className,text:e.textContent,box:[r.x,r.y,r.width,r.height],font_px:parseFloat(getComputedStyle(e).fontSize),lines:lines(e),max_lines:Number(e.dataset.lines||100),overflow:e.matches('.text,.cta')&&(e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1),outside:r.x<0||r.y<0||r.right>innerWidth+1||r.bottom>innerHeight+1}});
 const regions=[...document.querySelectorAll('.text,.cta,.wordmark')].map(e=>e.getBoundingClientRect());
 const overlaps=regions.some((a,i)=>regions.slice(i+1).some(b=>Math.min(a.right,b.right)>Math.max(a.left,b.left)+1&&Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+1));
 return {method:'chromium-dom/static41',elements,overlaps,overflow:overlaps||boxes.some(e=>!fits(e))||elements.some(e=>e.overflow||e.outside||e.lines>e.max_lines)};
};
'''


def _style_box(box):
    return ';'.join(f'{key}:{value*100:.4f}%' for key,value in zip(('left','top','width','height'),box))


def _text_box(box, centre=False):
    """The format zone is the maximum: the card hugs its text inside it, anchored to the zone's nearer edge
    (centred for skinned local formats), so a short hook does not leave an empty tail (Claude, 09.10.2026)."""
    left,top,width,height=box
    style=f'left:{left*100:.4f}%;width:{width*100:.4f}%;max-height:{height*100:.4f}%'
    if centre:return style+f';top:{(top+height/2)*100:.4f}%;transform:translateY(-50%)'
    if top+height/2>0.55:return style+f';bottom:{(1-top-height)*100:.4f}%'
    return style+f';top:{top*100:.4f}%'


def strings(value):
    if isinstance(value,list):return [str(x) for x in value if x]
    return [str(value)] if value else []


def visible_copy(item):
    return S.copy_parts(item['effective_snapshot'])


def html_document(item, source=None):
    from prompt_builder import load_presets
    s=item['effective_snapshot'];row=validate(load_presets(),s)
    w,h=RATIOS[s['ratio']];copy=visible_copy(item)
    for slot in row['text_slots']:
        text='\n'.join(copy[slot['role']])
        if len(text)>slot['max_chars']:raise ValueError(f"{row['id']}: {slot['role']} exceeds max_chars")
    font=S.font_profile(s['typography'])
    font_bytes=(HERE/'assets/fonts'/font['effective_file']).read_bytes()
    css="@font-face{font-family:FormatFont;src:url(data:font/ttf;base64,"+base64.b64encode(font_bytes).decode()+") format('truetype')}\n"
    brand=S.font_profile('sans');brand_bytes=(HERE/'assets/fonts'/brand['effective_file']).read_bytes()
    css+="@font-face{font-family:BrandFont;src:url(data:font/ttf;base64,"+base64.b64encode(brand_bytes).decode()+") format('truetype')}\n"
    css+=".cta,.wordmark{font-family:BrandFont}"+("" if s['typography'] in ('serif','mono','handwritten','slab') else " .body{font-family:BrandFont}")+"\n"
    css+=BASE_CSS+f'\n:root{{--accent:{"#0E93B8" if s["brand"]=="on" else "#8C4B34"}}} .hook{{{font["css"]}}}'
    if s['brand']=='on':css+='body{background-color:#F4F6F8}.cta{background:#0E93B8}'
    else:css+='.cta{color:#fff}'
    plate=''
    if source:
        encoded='data:image/png;base64,'+base64.b64encode(Path(source).read_bytes()).decode()
        plate='<img class="plate" alt="" src="'+encoded+'">'
        if row['family']=='blur_split':plate+='<img class="plate split-blur" alt="" src="'+encoded+'">'
    elif row['plate']['required']:raise ValueError('approved textless plate required')
    limits={r['role']:r for r in row['text_slots']};z={r['id']:r['box'] for r in zones(s)}
    body='';skin=SK.skin_of(row)
    if skin:css+=SK.CSS
    css+=SK.style_css(row,s['render_style'])
    if copy['hook']:
        blocks=''
        before,between,after=SK.chrome(skin) if skin else ('','','')
        for role in ('hook','body'):
            if not copy[role]:continue
            value=html.escape('\n'.join(copy[role]))
            if role=='hook' and s['text_layout']=='highlight_strips':value='<mark>'+value+'</mark>'
            if role=='body' and skin:value=SK.lines_html(copy[role])
            blocks+=f'<div class="role {role}" data-role="{role}" data-lines="{limits[role]["lines"]}">{value}</div>'
            if role=='hook':blocks+=between
        blocks=before+blocks+after
        body+=f'<main class="text" data-max="{round(w*.077)}" data-min="{round(w*.037)}" style="{_text_box(z["text"],centre=bool(skin) and not row["plate"]["required"])}">{blocks}</main>'
    if copy['cta']:
        body+=f'<div class="cta" data-role="cta" data-lines="{limits["cta"]["lines"]}" data-max="{round(w*.038)}" data-min="{round(w*.028)}" style="{_style_box(z["cta"])}">'+html.escape('\n'.join(copy['cta']))+'</div>'
    if s['brand']=='on' and row['family']!='native':body+='<div class="wordmark" data-role="brand">PersProtect</div>'
    decoration=''
    for index,box in enumerate(row.get('grid_tiles',[])):
        caption=''
        if index<len(copy['tiles']) and copy['tiles'][index]:
            lines=copy['tiles'][index]
            if len('\n'.join(lines))>limits['body']['max_chars']:raise ValueError('tile exceeds max_chars')
            caption=(f'<div class="text tile-copy" data-max="{round(w*.033)}" data-min="{round(w*.025)}">'
                     f'<div class="role" data-role="tile" data-lines="{limits["body"]["lines"]}">'+html.escape('\n'.join(lines))+'</div></div>')
        decoration+=f'<div class="tile" style="{_style_box(box)}">{caption}</div>'
    if row['family']=='diagram':decoration+='<div class="decoration" style="left:10%;top:30%;width:80%;height:54%"></div>'
    if s['text_layout']=='circle_quiz':decoration+='<div class="decoration" style="left:32%;top:7%;width:36%;height:30%;border:8px solid white;border-radius:50%;background:#ffffff55"></div>'
    template=(HERE/'presets'/row['overlay']['template']).read_text(encoding='utf-8')
    template=template.replace('<body ', '<body data-render="'+html.escape(s['render_style'],quote=True)+'" '+(f'class="skin-{skin}" ' if skin else ''))
    for key,value in dict(BASE_CSS=css,LAYOUT=s['text_layout'],PLATE=plate,DECORATION=decoration,CONTENT=body,FIT_SCRIPT=FIT_SCRIPT).items():template=template.replace('{{'+key+'}}',value)
    return template


def expected(item):
    cp=visible_copy(item);result=cp['hook']+cp['body']+[v for tile in cp['tiles'] for v in tile]+cp['cta']
    if item['effective_snapshot']['brand']=='on' and item['effective_snapshot']['static_format']['family']!='native':result+=['PersProtect']
    return result


def exact_ocr(wanted,lines):
    # Full-frame, one-to-one tokens: no fuzzy tolerance, no ignored UI words.
    if lines is None:return dict(status='UNVERIFIED',reason='OCR unavailable',ocr_lines=None)
    def tokens(text):
        normalized=unicodedata.normalize('NFKC',text).casefold().translate(str.maketrans({'’':"'",'‘':"'",'“':'"','”':'"','–':'-','—':'-'}))
        return re.findall(r"\w+(?:'\w+)*|[^\w\s]",normalized)
    tokenize=lambda xs:Counter(tokens(' '.join(xs)))
    want,got=tokenize(wanted),tokenize(lines)
    # OCR reading order may differ between separate zones; within each supplied
    # phrase, however, changing word order must never pass as the same copy.
    all_words=tokens(' '.join(lines))
    reordered=[]
    for phrase in wanted:
        words=tokens(phrase)
        if not any(all_words[i:i+len(words)]==words for i in range(len(all_words)-len(words)+1)):reordered.append(phrase)
    return dict(status='PASS' if want==got and not reordered else 'FAIL',missing=list((want-got).elements()),extra=list((got-want).elements()),phrase_mismatch=reordered,ocr_lines=lines)


def prepare_plates(batch,out,state):
    from lessons_static import save_items
    bdir=Path(batch);manifest=read_json(bdir/'batch.json')
    if manifest.get('mode')!='static_formats':raise ValueError('static_formats batch required')
    mapping_path=bdir/'format-plates.json'
    if mapping_path.exists():
        mapping=read_json(mapping_path)
        if mapping.get('parent_sha256')!=digest(manifest):raise ValueError('parent format plan changed; plate mapping is stale')
        return mapping
    plates=[];targets=[]
    for original in manifest['items']:
        if not original['plate_required']:continue
        it=deepcopy(original);s=it['effective_snapshot']
        it.update(copy={},method='format_plate',deferred_copy=deepcopy(s['copy']),target_format_id=it['id'])
        s.update(copy={},deferred_copy=deepcopy(s['copy']),format_plate=True)
        plates.append(it);targets.append(original['id'])
    if not plates:return dict(items=[],credits=0,reason='all formats are local')
    planned=save_items(plates,out,state,'format_plates',format_parent=str(bdir.resolve()))
    mapping=dict(plate_batch=planned['batch_id'],items=[dict(target=target,source=it['id']) for target,it in zip(targets,planned['items'])],credits=0,
                 parent_sha256=digest(manifest),state_dir=str(Path(state).resolve()),out_dir=str(Path(out).resolve()))
    write_json(mapping_path,mapping)
    return mapping


def _sources(bdir,manifest,plates,state,out):
    from lessons_static import approved_source
    mapping=read_json(bdir/'format-plates.json',{})
    if plates and Path(plates).name!=mapping.get('plate_batch'):raise ValueError('plate batch mismatch')
    sources={}
    for it in manifest['items']:
        if not it['plate_required']:continue
        row=next((r for r in mapping.get('items',[]) if r['target']==it['id']),None)
        if not row:raise ValueError('run formats plates; approve generated textless sources first')
        source,rec,path,sha=approved_source(row['source'],out,state)
        if source.get('method')!='format_plate' or source.get('target_format_id')!=it['id'] or source['deferred_copy']!=it['copy'] or source['prompt']!=it['prompt']:raise ValueError('source plate does not match format snapshot')
        sources[it['id']]=dict(path=path,sha256=sha,source_id=row['source'])
    return sources


def render_batch(batch,only=None,rasterizer=None,engine=None,plates=None,state=None,out=None,sources=None):
    from prompt_builder import load_presets
    from anim_qa import aggregate
    from imagecheck import verify_image,read_dimensions
    from textcheck import ocr
    bdir=Path(batch);manifest=read_json(bdir/'batch.json')
    if manifest.get('mode')!='static_formats':raise ValueError('static_formats batch required')
    if only and set(only)-{i['id'] for i in manifest['items']}:raise ValueError('unknown still ID')
    mapping=read_json(bdir/'format-plates.json',{})
    if mapping and mapping.get('parent_sha256')!=digest(manifest):raise ValueError('stale plate mapping')
    state=Path(state or mapping.get('state_dir') or HERE/'state');out=Path(out or mapping.get('out_dir') or bdir.parent)
    selected=dict(manifest,items=[i for i in manifest['items'] if not only or i['id'] in only])
    sources=_sources(bdir,selected,plates,state,out) if sources is None else sources
    dest=bdir/'stills';dest.mkdir(parents=True,exist_ok=True);presets=load_presets();engine=engine or ocr
    def render(browser):
        result=read_json(dest/'qa.json',{})
        for item in manifest['items']:
            if only and item['id'] not in only:continue
            validate(presets,item['effective_snapshot'])
            source=sources.get(item['id']);plate_qa=dict(status='PASS',reason='local only')
            if source:
                if file_hash(Path(source['path']))!=source['sha256']:raise ValueError('plate SHA changed')
                plate_qa=exact_ocr([],engine(Path(source['path'])))
                if plate_qa['status']!='PASS':
                    result[item['id']]=dict(status=plate_qa['status'],plate=plate_qa,credits=0,visual_review='pending')
                    write_json(dest/'qa.json',result);continue
            doc=html_document(item,source['path'] if source else None)
            (dest/(item['id']+'.html')).write_text(doc,encoding='utf-8')
            media=dest/(item['id']+'.png');w,h=RATIOS[item['ratio']]
            if rasterizer:evidence=rasterizer(item,media,doc)
            else:
                page=browser.browser.new_page()
                try:
                    page.set_viewport_size(dict(width=w,height=h));page.set_content(doc)
                    evidence=page.evaluate('()=>window.formatMeasure()');page.screenshot(path=str(media))
                finally:page.close()
            technical=verify_image(media).get('ok') and read_dimensions(media)==(w,h)
            checks=dict(technical=dict(status='PASS' if technical else 'FAIL'),
                        layout=dict(status='FAIL' if evidence.get('overflow',True) else 'PASS',evidence=evidence),
                        copy=dict(status='PASS'),text=exact_ocr(expected(item),engine(media)) if technical else dict(status='UNVERIFIED'),plate=plate_qa)
            result[item['id']]=dict(checks,status=aggregate(checks),spec_sha256=digest(item),media_sha256=file_hash(media),credits=0,
                                   source={k:str(v) if isinstance(v,Path) else v for k,v in (source or {}).items()},font_status=item['font_status'],visual_review='pending')
            write_json(dest/(item['id']+'.layout.json'),evidence);write_json(dest/'qa.json',result)
        return result
    with state_lock(bdir):
        if rasterizer:return render(None)
        from anim_render import ChromiumStates
        with ChromiumStates(bdir,check_music=False) as browser:return render(browser)


def verdict(batch,iid,value,reviewer,reason):
    from core import now_iso,unattended
    if unattended() or not reviewer.strip() or S.AGENT.search(reviewer) or value not in ('approve','reject','rework'):raise ValueError('human still verdict required')
    bdir=Path(batch);manifest=read_json(bdir/'batch.json');it=next((i for i in manifest['items'] if i['id']==iid),None)
    if not it:raise ValueError('unknown still')
    with state_lock(bdir):
        path=bdir/'stills/verdicts.json';data=read_json(path,{})
        data[iid]=dict(v=value,reviewer=reviewer,reason=reason,at=now_iso(),media_sha256=file_hash(bdir/'stills'/(iid+'.png')),spec_sha256=digest(it));write_json(path,data)
    return data[iid]


def export(batch):
    import shutil
    bdir=Path(batch);manifest=read_json(bdir/'batch.json');qa=read_json(bdir/'stills/qa.json');verdicts=read_json(bdir/'stills/verdicts.json',{});items=[]
    for it in manifest['items']:
        v=verdicts.get(it['id'],{});q=qa.get(it['id'],{});media=bdir/'stills'/(it['id']+'.png')
        if v.get('v')!='approve':continue
        if not v.get('reviewer') or S.AGENT.search(v['reviewer']) or q.get('status')!='PASS' or any(q.get(k,{}).get('status')!='PASS' for k in ('technical','layout','copy','text','plate')):raise ValueError('human approval and passing QA required')
        if q.get('spec_sha256')!=digest(it) or v.get('spec_sha256')!=digest(it) or q.get('media_sha256')!=file_hash(media) or v.get('media_sha256')!=file_hash(media):raise ValueError('stale format QA or verdict')
        source=q.get('source',{})
        if source and file_hash(Path(source['path']))!=source['sha256']:raise ValueError('plate changed')
        items.append(dict(it,qa=q,human=v))
    if not items:raise ValueError('no human-approved format stills')
    dest=bdir/'export-stills';dest.mkdir(exist_ok=True)
    for it in items:shutil.copyfile(bdir/'stills'/(it['id']+'.png'),dest/(it['id']+'.png'))
    write_json(dest/'manifest.json',dict(batch_id=manifest['batch_id'],items=items,credits=0));return dest
