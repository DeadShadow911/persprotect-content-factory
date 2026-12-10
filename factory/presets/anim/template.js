// Deterministic DOM fitting and pixel evidence; shared by all local templates.
let currentSpec, currentRules, effectiveBoxes, resolvedStyle;
const phonePath='M22 16.9v3a2 2 0 0 1-2.18 2A19.8 19.8 0 0 1 3.09 5.18 2 2 0 0 1 5.08 3h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.69 2.79a2 2 0 0 1-.45 2.11L9.05 10.9a16 16 0 0 0 6.05 6.05l1.28-1.27a2 2 0 0 1 2.11-.45c.89.33 1.83.56 2.79.69A2 2 0 0 1 22 16.9z';
function role(l){return l.id.startsWith('label_')?'honesty_label':l.id==='hook'?'hook':l.id==='kicker'?'kicker':l.type==='cta'?'cta':l.type==='label'?(l.id.startsWith('panel_label_')||l.ocr==='structural'?'body':'label'):'body';}
function rectArray(b){return [b.x,b.y,b.width,b.height];}
function textLines(text){const r=document.createRange();r.selectNodeContents(text);return Array.from(r.getClientRects()).filter(b=>b.width>0&&b.height>0).map(rectArray);}
function glyphLines(text){
 const walker=document.createTreeWalker(text,NodeFilter.SHOW_TEXT),parts=[];let node;
 while(node=walker.nextNode())for(const m of node.textContent.matchAll(/\S+/g)){
  const r=document.createRange();r.setStart(node,m.index);r.setEnd(node,m.index+m[0].length);
  for(const b of r.getClientRects())if(b.width>0)parts.push({text:m[0],bbox:rectArray(b)});
 }
 const rows=[];for(const p of parts){let row=rows.find(r=>Math.abs(r.y-p.bbox[1])<4);if(!row){row={y:p.bbox[1],parts:[]};rows.push(row);}row.parts.push(p);}
 return rows.sort((a,b)=>a.y-b.y).map(r=>{const ps=r.parts.sort((a,b)=>a.bbox[0]-b.bbox[0]),x=Math.min(...ps.map(p=>p.bbox[0])),y=Math.min(...ps.map(p=>p.bbox[1])),right=Math.max(...ps.map(p=>p.bbox[0]+p.bbox[2])),bottom=Math.max(...ps.map(p=>p.bbox[1]+p.bbox[3]));return {text:ps.map(p=>p.text).join(' '),bbox:[x,y,right-x,bottom-y],words:ps};});
}
function primitives(){return Array.from(document.querySelectorAll('.layer svg path')).map((p,i)=>{
 const m=p.getScreenCTM(),b=p.getBBox(),sw=parseFloat(getComputedStyle(p).strokeWidth),ve=getComputedStyle(p).vectorEffect,pad=2+sw/2*(ve==='non-scaling-stroke'?1:Math.max(Math.hypot(m.a,m.b),Math.hypot(m.c,m.d))),points=[[b.x,b.y],[b.x+b.width,b.y],[b.x,b.y+b.height],[b.x+b.width,b.y+b.height]].map(([x,y])=>new DOMPoint(x,y).matrixTransform(m));
 const x=Math.min(...points.map(p=>p.x))-pad,y=Math.min(...points.map(p=>p.y))-pad,right=Math.max(...points.map(p=>p.x))+pad,bottom=Math.max(...points.map(p=>p.y))+pad;
 return {id:'primitive_'+i,kind:'svg_stroke',group:p.closest('.layer').dataset.group,bbox:[x,y,right-x,bottom-y],d:p.getAttribute('d'),matrix:[m.a,m.b,m.c,m.d,m.e,m.f],stroke_width:sw,vector_effect:ve,padding_px:2};
});}
function primitiveMask(items){return `<svg xmlns="http://www.w3.org/2000/svg" width="${currentSpec.canvas.width}" height="${currentSpec.canvas.height}">`+items.map(p=>`<path d="${p.d}" transform="matrix(${p.matrix.join(' ')})" fill="none" stroke="white" stroke-width="${p.stroke_width}" vector-effect="${p.vector_effect||'none'}" stroke-linecap="round" stroke-linejoin="round"/>`).join('')+'</svg>';}
function fits(e,px,maxLines){
 e.style.fontSize=px+'px';const text=e.querySelector('[data-text]'), lines=textLines(text), box=e.getBoundingClientRect();
 const tops=new Set(lines.map(b=>Math.round(b[1])));
 return tops.size<=maxLines && e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1 &&
  lines.every(b=>b[0]>=box.x-.5&&b[1]>=box.y-.5&&b[0]+b[2]<=box.right+.5&&b[1]+b[3]<=box.bottom+.5);
}
function autoFit(e,min,max,maxLines){
 if(!fits(e,min,maxLines))throw Error('overflow: '+e.id+' at minimum '+min);
 let lo=Math.ceil(min),hi=Math.floor(max);while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(fits(e,mid,maxLines))lo=mid;else hi=mid-1;}
 const nextFits=lo<max?fits(e,lo+1,maxLines):false;fits(e,lo,maxLines);return {min_px:min,max_px:max,max_lines:maxLines,chosen_px:lo,next_fits:nextFits,algorithm:'binary-search-dom/v1'};
}
function fill(s,p,rules){
 currentSpec=s;currentRules=rules;document.body.replaceChildren();document.body.style.filter='none';document.documentElement.style.width=s.canvas.width+'px';document.documentElement.style.height=s.canvas.height+'px';
 resolvedStyle=s.resolved_style||{colors:p.color_profile[s.color_profile],font:p.font_profile[s.font_profile],weights:{},chrome:{cta:'brand_white',marker:'phrase'}};
 const color=resolvedStyle.colors,font=resolvedStyle.font;effectiveBoxes={};
 for(const [k,v] of Object.entries(color))document.documentElement.style.setProperty('--'+k,s.brand.palette[v]);
 for(const l of s.layers){
  const e=document.createElement('div');e.id=l.id;e.className='layer '+l.type;e.dataset.group=l.group;
  const rr=role(l),base=rules.roles[rr],px=l.font_px|| (l.id==='hook'?base.min_px:rr==='body'?font.body_px:rr==='kicker'?font.kicker_px:rr==='cta'?font.cta_px:rr==='honesty_label'?44:font.label_px);
  Object.assign(e.style,{left:l.bbox[0]+'px',top:l.bbox[1]+'px',width:l.bbox[2]+'px',height:l.bbox[3]+'px',zIndex:l.z,color:'var(--text)',fontWeight:font.weight,fontSize:px*s.canvas.width/rules.canvas_width+'px'});
  e.style.fontWeight=resolvedStyle.weights[rr]||font.weight;
  if(s.canvas.ratio==='1:1'&&l.type==='list_item')e.style.paddingTop=e.style.paddingBottom='8px';
  if(l.id==='background'){e.style.background='var(--background)';if(l.paper_grain)e.classList.add('paper-grain');}
  else if(l.type==='image'){
   const img=document.createElement('img');img.src=l.id==='art'?s.art_uri:s.source.file;Object.assign(img.style,{width:'100%',height:'100%',objectFit:'cover',objectPosition:'center'});e.append(img);
   if(l.crop_norm)e.dataset.crop=JSON.stringify(l.crop_norm);
  }else{
   if(l.type==='card'||l.type==='list_item'){e.style.background='var(--card)';e.style.color='var(--text)';}
   if(l.type==='cta'){e.style.background=s.brand.palette.accent;e.style.color=resolvedStyle.chrome.cta==='ink_on_accent'?s.brand.palette.ink:s.brand.palette.white;e.style.borderRadius=resolvedStyle.chrome.cta_shape==='printed'?'4px':'40px';}
   if(l.type==='label'){e.style.background='var(--card)';e.style.color='var(--text)';}
   if(l.id==='wordmark'){e.style.fontSize='36px';e.style.fontWeight='600';e.style.background='var(--card)';e.style.width='max-content';e.style.maxWidth='266px';}
   if(l.id==='kicker'){e.style.padding='0 16px';e.style.borderRadius=resolvedStyle.chrome.kicker==='pill'?'30px':'0';if(resolvedStyle.chrome.kicker==='eyebrow')e.style.background='transparent';}
   if(l.type==='editorial'){e.style.borderTop='3px solid '+s.brand.palette.accent;e.style.padding='20px 0';e.style.alignItems='flex-start';}
   if(l.editorial_rule)e.style.background=s.brand.palette.accent;
   if(l.inset_top)e.style.paddingTop=l.inset_top+'px';
   if(l.inset_left){e.style.paddingLeft=l.inset_left+'px';e.style.paddingTop=e.style.paddingBottom='8px';}
   if(l.panel_theme){e.style.background=l.panel_theme==='ink'?s.brand.palette.ink:s.brand.palette.white;e.style.color=l.panel_theme==='ink'?s.brand.palette.white:s.brand.palette.ink;}
   if(l.id==='hook'){
    e.classList.add('hook');if(!l.surface){e.style.background=s.template.id==='A14'?'transparent':'var(--card)';e.style.color='var(--text)';e.style.borderRadius='20px';e.style.padding='18px 12px';}
   }
   if(l.ocr==='structural'){e.classList.add('badge');e.style.background=s.brand.palette.accent;e.style.color=s.brand.palette.ink;e.style.borderRadius=resolvedStyle.chrome.badge==='square'?'6px':resolvedStyle.chrome.badge==='inline'?'0':'50%';}
   if(l.structural_style==='margin'){e.classList.remove('badge');e.classList.add('margin-number');e.style.background='transparent';e.style.color='var(--text)';e.style.padding='0';e.style.fontWeight='700';}
   if(l.honesty_chip){e.classList.add('honesty-chip');e.style.background=s.brand.palette.white;e.style.color=s.brand.palette.ink;e.style.padding='0 16px';e.style.fontWeight='400';e.style.lineHeight='1.1';}
   if(l.ink_band){e.classList.add('ink-band');e.style.padding='24px';e.style.borderTop='0';}
   if(l.editorial_compact){e.style.padding='8px 0';e.style.lineHeight='1.12';}
   if(l.compact_card)e.style.padding=(l.card_padding??8)+'px 26px';
   if(l.local_scrim){e.style.background=s.brand.palette.ink;e.style.color=s.brand.palette.white;e.style.padding=l.hero_body?'8px 12px':l.id==='hook'?'18px 12px':'8px 12px';e.style.borderRadius='4px';}
   if(l.icon_above){e.classList.add('icon-above');}
   if(l.surface){e.classList.add('surface');if(l.type!=='cta')e.style.color=s.template.id==='A06'?s.brand.palette.white:s.brand.palette.ink;if(l.type==='cta')e.style.fontSize=currentRules.roles.cta.min_px*s.canvas.width/currentRules.canvas_width+'px';}
   if(l.icon){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',phonePath);svg.append(path);e.append(svg);
    const paths={phone:phonePath,list:'M5 5h14M5 12h14M5 19h14',form:'M6 3h12v18H6zM9 8h6M9 12h6M9 16h4',search:'M17 17l5 5M19 10a9 9 0 1 1-18 0 9 9 0 0 1 18 0',refresh:'M20 7a9 9 0 1 0 1 9M20 2v6h-6',arrow_down:'M12 2v19M5 14l7 7 7-7',arrow_right:'M2 12h19M14 5l7 7-7 7'};
    path.setAttribute('d',paths[l.icon]);
    if(l.icon==='row_turn'){svg.setAttribute('viewBox','0 0 456 24');path.setAttribute('d','M450 0V10H6V22M0 16L6 22L12 16');path.setAttribute('vector-effect','non-scaling-stroke');}
    if(l.type==='decoration')Object.assign(svg.style,{width:'100%',height:'100%',flex:'1'});
    else if(l.id!=='notification'){const px=l.icon_px||64;svg.style.width=svg.style.height=px+'px';svg.style.flex='0 0 '+px+'px';}
    if(l.icon==='elbow_right'||l.icon==='elbow_left'){svg.setAttribute('viewBox','0 0 80 32');path.setAttribute('d',l.icon==='elbow_right'?'M4 0H60V28H20M28 20L20 28L28 32':'M76 0H20V28H60M52 20L60 28L52 32');path.setAttribute('vector-effect','non-scaling-stroke');}
   }
   if(l.copy_ref){const span=document.createElement('span');span.dataset.text=l.copy_ref;const text=s.copy[l.copy_ref];
    if(l.id==='hook'&&!l.surface&&l.marker_rule&&resolvedStyle.chrome.marker==='phrase'){const match=text.match(/^(.*?)([\p{L}\p{N}'-]+)([^\p{L}\p{N}]*$)/u);if(match){span.append(document.createTextNode(match[1]));const mark=document.createElement('span');mark.className='marker';mark.textContent=match[2];mark.style.color=s.brand.palette.ink;span.append(mark,document.createTextNode(match[3]));}else span.textContent=text;}else span.textContent=text;
    if(l.safe_spans){const value=span.textContent;span.replaceChildren();const safe=value.split(new RegExp('('+l.safe_spans.join('|')+')','g'));for(const piece of safe){if(l.safe_spans.includes(piece)){const frag=document.createElement('span');frag.className='safe-span';frag.textContent=piece;span.append(frag);}else span.append(document.createTextNode(piece));}}
    e.append(span);
   }
  }
  // Shape-only decoration: no alternate source of visible strings.
  if(l.photo_scrim)e.style.background='#16181baa';
  if(l.note_card){e.style.background=l.panel_theme==='ink'?s.brand.palette.ink:s.brand.palette.white;e.style.borderRadius='12px';}
  if(l.mask_bar){e.style.background=s.brand.palette.ink;e.style.borderRadius='2px';}
  if(l.neutral_bullet){e.style.background=l.panel_theme==='ink'?s.brand.palette.white:s.brand.palette.ink;e.style.borderRadius='50%';}
  if(l.message_bubble){e.style.background=s.brand.palette.surface_alt;e.style.borderRadius='16px';e.style.padding='12px';}
  // Native layouts opt in layer-by-layer; legacy DOM/styles remain untouched.
  if(l.native_text){
   if(!l.honesty_chip&&!l.message_bubble)e.style.background='transparent';
   e.style.color=l.panel_theme==='ink'?s.brand.palette.white:s.brand.palette.ink;
   e.style.padding=l.message_bubble?'20px':l.honesty_chip?'0 16px':'0';
   e.style.borderRadius=l.message_bubble?'22px':'0';e.style.boxShadow='none';
   e.style.fontWeight=String(l.font_weight);if(l.id==='hook'){e.style.lineHeight='1';e.style.paddingTop='14px';}
  }
  if(l.native_canvas)e.style.background=l.panel_theme==='ink'?s.brand.palette.ink:s.brand.palette.surface_alt;
  if(l.field_highlight)e.classList.add('field-highlight');
  if(l.board_card){e.classList.add('board-card');e.style.background=s.brand.palette.white;e.style.padding='16px 20px';e.style.borderRadius='12px';e.style.boxShadow='none';}
  if(l.board_rule)e.style.background='#8A8D93';
  if(l.process_line)e.style.background='#8A8D93';
  if(l.open_circle){e.style.background=s.brand.palette.ink;e.style.border='3px solid '+s.brand.palette.white;}
  if(l.clip_viewport){const [x,y,w,h]=l.bbox,[vx,vy,vw,vh]=l.clip_viewport;e.style.clipPath=`inset(${Math.max(0,vy-y)}px ${Math.max(0,x+w-vx-vw)}px ${Math.max(0,y+h-vy-vh)}px ${Math.max(0,vx-x)}px)`;}
  document.body.append(e);
 }
}
async function fit(){
 await document.fonts.ready;for(const weight of [400,600,700]){await document.fonts.load(weight+' 46px Geist');if(!document.fonts.check(weight+' 46px Geist'))throw Error('Packaged Geist unavailable');}
 await Promise.all(Array.from(document.images).map(i=>i.decode()));
 const hook=document.getElementById('hook');if(hook){const r=currentRules.roles.hook;const factor=currentSpec.canvas.width/currentRules.canvas_width;hook.autoFit=autoFit(hook,r.min_px*factor,currentSpec.font_max_px||r.max_px*factor,r.max_lines);}
 const hl=currentSpec.layers.find(l=>l.id==='hook');
 if(hl&&hl.dynamic_height){
  const b=hook.querySelector('[data-text]').getBoundingClientRect(),old=hl.bbox[3],height=Math.ceil(b.height+36),delta=old-height;
  hook.style.height=height+'px';
  // Reflow the content area from measured headline height, keeping CTA/labels pinned.
  const flow=currentSpec.layers.filter(l=>l.flow),start=hl.bbox[1]+old+32;
  const cta=currentSpec.layers.find(l=>l.id==='cta'),end=cta.bbox[1]-24;
  for(const l of flow){const e=document.getElementById(l.id),box=l.bbox;const yy=start-delta+(box[1]-start)*(end-start+delta)/(end-start);
   e.style.top=yy+'px';e.style.height=box[3]*(end-start+delta)/(end-start)+'px';}
 }
 if(currentSpec.layout_variant==='photo_band'){
  const photo=currentSpec.layers.find(l=>l.id==='art'),e=document.getElementById('art'),hookBox=hook.getBoundingClientRect();
  e.style.top=(hookBox.bottom+24)+'px';e.style.height=photo.bbox[3]+'px';
  const first=currentSpec.layers.find(l=>l.content_height);if(first)document.getElementById(first.id).style.top=(hookBox.bottom+24+photo.bbox[3]+12)+'px';
 }
 for(const l of currentSpec.layers){const e=document.getElementById(l.id);
  if(l.native_text&&l.id!=='hook'&&!fits(e,l.font_px,l.max_lines|| (l.type==='label'?1:6)))throw Error('overflow: '+l.id+' at minimum '+l.font_px);
  if(l.native_text&&l.surface){const a=currentSpec.layers.find(v=>v.id==='art'),b=e.getBoundingClientRect(),lines=textLines(e.querySelector('[data-text]'));
   if(a.clip_viewport){const [x,y,w,h]=a.clip_viewport;if(lines.some(v=>v[0]<x||v[1]<y||v[0]+v[2]>x+w||v[1]+v[3]>y+h))throw Error('overflow: '+l.id+' outside photo viewport');}
  }
  if(l.content_width){const text=e.querySelector('[data-text]');e.style.width='max-content';e.style.maxWidth=l.bbox[2]+'px';const b=text.getBoundingClientRect();if(b.width+(l.id==='kicker'||l.honesty_chip?32:24)>l.bbox[2]+1)throw Error('overflow: '+l.id+' content-width');}
  if(l.crop_norm){const img=e.querySelector('img'),[nx,ny,nw,nh]=l.crop_norm,b=e.getBoundingClientRect(),sc=(l.hero_contain?Math.min:Math.max)(b.width/(img.naturalWidth*nw),b.height/(img.naturalHeight*nh));Object.assign(img.style,{position:'absolute',width:img.naturalWidth*sc+'px',height:img.naturalHeight*sc+'px',left:(b.width-img.naturalWidth*nw*sc)/2-nx*img.naturalWidth*sc+'px',top:(b.height-img.naturalHeight*nh*sc)/2-ny*img.naturalHeight*sc+'px'});if(l.hero_contain)img.style.clipPath=`inset(${ny*100}% ${(1-nx-nw)*100}% ${(1-ny-nh)*100}% ${nx*100}%)`;}
  if(l.hero_crop){const img=e.querySelector('img'),c=l.hero_crop;Object.assign(img.style,{position:'absolute',width:img.naturalWidth*c.scale+'px',height:img.naturalHeight*c.scale+'px',left:(c.origin[0]-l.bbox[0])+'px',top:(c.origin[1]-l.bbox[1])+'px'});}
  effectiveBoxes[l.id]=rectArray(e.getBoundingClientRect());
 }
 if(currentSpec.layers.some(l=>l.content_height)){
  const paragraphs=currentSpec.layers.filter(l=>l.content_height);let cursor=parseFloat(document.getElementById(paragraphs[0].id).style.top);
  const gap=paragraphs[0].content_gap??(currentSpec.layout_variant==='photo_band'?12:36);
  for(const l of paragraphs){const e=document.getElementById(l.id);e.style.top=cursor+'px';const textH=e.querySelector('[data-text]').getBoundingClientRect().height,icon=e.querySelector('svg'),iconH=icon?icon.getBoundingClientRect().height:0;const h=Math.ceil(Math.max(textH,iconH)+(l.content_padding|| (l.ink_band?48:36)));e.style.height=h+'px';effectiveBoxes[l.id]=rectArray(e.getBoundingClientRect());for(const n of currentSpec.layers.filter(n=>n.parent_id===l.id)){const el=document.getElementById(n.id);el.style.top=(cursor+12)+'px';effectiveBoxes[n.id]=rectArray(el.getBoundingClientRect());}cursor+=h+gap;}
  const cta=currentSpec.layers.find(l=>l.id==='cta');if(cursor-gap>cta.bbox[1]-24)throw Error('overflow: '+paragraphs.at(-1).id+' '+currentSpec.layout_variant+' body capacity');
 }
}
function state(mode,id){
 document.body.classList.toggle('no-text',mode==='under');
 for(const e of document.querySelectorAll('.layer')){
  e.style.visibility=mode==='all'||mode==='under'||(mode==='base'&&['background','art','source'].includes(e.id))||(mode==='sprite'&&e.id===id)?'visible':'hidden';
  e.style.opacity='1';e.style.transform='';e.style.transformOrigin='';e.classList.remove('current','cumulative','past');
 }
 if(mode==='sprite'&&id){const l=currentSpec.layers.find(l=>l.id===id);if(l.motion.preset==='sequential_highlight')document.getElementById(id).classList.add('current',...(l.highlight_retain?['cumulative']:[]));}
}
function atTime(t){
 state('all');const s=currentSpec,tr=s.keyframes[Math.min(s.keyframes.length-1,Math.round(t*s.canvas.fps))];
 for(const l of s.layers){const e=document.getElementById(l.id),m=l.motion;let alpha=1,scale=1,yy=0;
  if(m.preset==='sequential_highlight'){const idx=m.order.indexOf(l.id),at=l.reveal_at_s??m.at_s[idx];alpha=at===0?1:Math.max(0,Math.min(1,(t-at)/m.fade_s));
   const active=t>=m.at_s[idx]&&(l.highlight_retain||idx===m.at_s.length-1||t<m.at_s[idx+1]);
   e.classList.toggle('current',active);e.classList.toggle('cumulative',active&&!!l.highlight_retain);e.classList.toggle('past',t>=m.at_s[idx]&&!active);
  }else if(m.preset==='text_pop'||m.preset==='text_slide'){const u=Math.max(0,Math.min(1,(t-m.at_s)/(m.preset==='text_pop'?.25:.35)));alpha=u;if(m.preset==='text_pop')scale=.92+.08*u;else yy=m.offset_px*Math.pow(1-u,3);}
  e.style.opacity=String(alpha);
  if(l.group==='world'||l.group.startsWith('surface:')){
   const b=effectiveBoxes[l.id];e.style.transformOrigin=(s.canvas.width/2-b[0])+'px '+(s.canvas.height/2-b[1])+'px';
   e.style.transform=`translate(${-tr.x*s.canvas.width}px,${-tr.y*s.canvas.height}px) scale(${tr.scale})`;
  }else e.style.transform=`translateY(${yy}px) scale(${scale})`;
 }
}
async function resizedFrame(uri,width){
 const img=new Image();img.src=uri;await img.decode();const c=document.createElement('canvas');c.width=width;c.height=Math.round(img.height*width/img.width);
 c.getContext('2d').drawImage(img,0,0,c.width,c.height);return c.toDataURL('image/png');
}
async function cropFrame(uri,box){
 const img=new Image();img.src=uri;await img.decode();const [x,y,w,h]=box,c=document.createElement('canvas');c.width=w;c.height=h;
 c.getContext('2d').drawImage(img,x,y,w,h,0,0,w,h);return c.toDataURL('image/png');
}
function layout(s){return {effective_boxes:effectiveBoxes,primitives:primitives(),derived_geometry:'content-height-dom/v1',elements:s.layers.filter(l=>l.copy_ref).map(l=>{
 const e=document.getElementById(l.id),text=e.querySelector('[data-text]'),rect=text.getBoundingClientRect(),cs=getComputedStyle(text),mark=text.querySelector('.marker'),lines=textLines(text);
 const bbox=lines.length?[Math.min(...lines.map(b=>b[0])),Math.min(...lines.map(b=>b[1])),Math.max(...lines.map(b=>b[0]+b[2]))-Math.min(...lines.map(b=>b[0])),Math.max(...lines.map(b=>b[1]+b[3]))-Math.min(...lines.map(b=>b[1]))]:rectArray(rect);
 const marker=mark?{z:Number(getComputedStyle(mark,'::before').zIndex),start:.55,end:.92,bbox:rectArray(mark.getBoundingClientRect()),foreground:getComputedStyle(mark).color}:null;
 return {id:l.id,copy_ref:l.copy_ref,group:l.group,text:text.textContent,bbox,line_boxes:lines,lines:glyphLines(text),scrollWidth:e.scrollWidth,scrollHeight:e.scrollHeight,clientWidth:e.clientWidth,clientHeight:e.clientHeight,
  font_family:cs.fontFamily,font_px:parseFloat(cs.fontSize),font_weight:Number(cs.fontWeight),foreground:cs.color,role:role(l),max_lines:l.id==='hook'?currentRules.roles.hook.max_lines:l.id.startsWith('panel_label_')?2:l.type==='label'?1:6,overflow:'error',ocr:l.ocr||'required',marker,auto_fit:e.autoFit||null};
 }),source:s.source?s.layers.find(l=>l.id==='source').bbox:null};}
async function measureContrast(worldUri,underUri,elements,s){
 const load=async uri=>{const i=new Image();i.src=uri;await i.decode();return i;},world=await load(worldUri),under=await load(underUri);
 const c=document.createElement('canvas');c.width=s.canvas.width;c.height=s.canvas.height;const ctx=c.getContext('2d',{willReadFrequently:true});
 const lum=rgb=>rgb.map(v=>{v/=255;return v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4);}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
 const contrast=(fg,bg)=>{const a=lum(fg),b=lum(bg);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);};
 // Include all camera frames, rather than assuming brightness extrema equal zoom extrema.
 const answer=elements.map(()=>({minimum:Infinity,samples:0,at_s:0,background_rgb:null,method:'rendered-pixels/v1'}));
 for(const tr of s.keyframes){
  ctx.clearRect(0,0,c.width,c.height);ctx.save();ctx.translate(c.width/2-tr.x*c.width,c.height/2-tr.y*c.height);ctx.scale(tr.scale,tr.scale);ctx.drawImage(world,-c.width/2,-c.height/2);ctx.restore();ctx.drawImage(under,0,0);
  // Sample a regular 16px grid over each actual line rectangle, including corners.
  for(let i=0;i<elements.length;i++){
   const e=elements[i],fg=e.foreground.match(/[\d.]+/g).slice(0,3).map(Number),a=answer[i];
   for(const orig of e.line_boxes){const b=e.group.startsWith('surface:')?[(orig[0]-c.width/2)*tr.scale+c.width/2-tr.x*c.width,(orig[1]-c.height/2)*tr.scale+c.height/2-tr.y*c.height,orig[2]*tr.scale,orig[3]*tr.scale]:orig;const x0=Math.max(0,Math.floor(b[0])),y0=Math.max(0,Math.floor(b[1])),w=Math.min(c.width-x0,Math.ceil(b[2])),h=Math.min(c.height-y0,Math.ceil(b[3]));if(w<=0||h<=0)continue;
    const pixels=ctx.getImageData(x0,y0,w,h).data;
    const xs=[],ys=[];for(let xx=0;xx<w;xx+=16)xs.push(xx);for(let yy=0;yy<h;yy+=16)ys.push(yy);if(xs.at(-1)!==w-1)xs.push(w-1);if(ys.at(-1)!==h-1)ys.push(h-1);
    for(const yy of ys)for(const xx of xs){
     const pos=(yy*w+xx)*4,rgb=Array.from(pixels.slice(pos,pos+3)),v=contrast(fg,rgb);a.samples++;if(v<a.minimum){a.minimum=v;a.at_s=tr.at_s;a.background_rgb=rgb;}
    }
   }
  }
 }
 return answer;
}
