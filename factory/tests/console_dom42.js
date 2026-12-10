// Execute the actual shipped UI in a local fake DOM. No browser, packages or network.
'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element {
  constructor(tag){this.tagName=tag.toUpperCase();this.dataset={};this.children=[];this.disabled=false;this.value='';this.classList={add(){},remove(){}}}
  append(...kids){this.children.push(...kids)}
  replaceChildren(...kids){this.children=kids}
  setAttribute(){}
  querySelectorAll(){return []}
  addEventListener(){}
  async click(){if(!this.disabled&&this.onclick)await this.onclick()}
}
const elements=new Map();
const ctx={console,setTimeout,clearTimeout,URL,encodeURIComponent,Element,
  document:{documentElement:{dataset:{}},querySelector(key){if(!elements.has(key))elements.set(key,new Element('div'));return elements.get(key)},querySelectorAll(){return []},createElement(tag){return new Element(tag)}},
  localStorage:{getItem(){return null},setItem(){}},sessionStorage:{getItem(){return null},setItem(){}},matchMedia(){return {matches:false}},
  fetch(){throw Error('unexpected fetch in deterministic UI test')}
};
elements.set('meta[name="console-token"]',{content:'test-token'});
vm.createContext(ctx);
const html=fs.readFileSync(process.argv[2],'utf8');
const code=html.match(/<script nonce="__NONCE__">([\s\S]*?)<\/script>/)[1];
assert(!code.includes('innerHTML'));
vm.runInContext(code.replace("show(current?'current':'new');",''),ctx);
(async()=>{
  await vm.runInContext(`(async()=>{
    let calls=0;
    api=async()=>{calls++;throw Error('connection lost after submit')};
    const b=generationButton({blocked:false,label:'Generate 1',offer_id:'offer'},'STU-1','sample',new Element('section'));
    await b.click();await b.click();
    if(calls!==1||!b.disabled||b.dataset.locked!=='1'||!b.textContent.startsWith('status'))throw Error('unknown outcome enabled a second send');
    const blocked=generationButton({blocked:true},'STU-1','sample',new Element('section'));
    await blocked.click();if(calls!==1||!blocked.disabled)throw Error('journal unknown enabled send');
    const unsafe=el('p','<img src=x onerror=evil()>');
    if(unsafe.textContent!=='<img src=x onerror=evil()>')throw Error('text was interpreted');
    const sent=[];
    let shown={order:'STU-1',version:4,stage:'image',sha256:'a'.repeat(64),files:[{media_path:'out/X.png',sha256:'a'.repeat(64)}]};
    api=async(op,args)=>{sent.push({op,args});if(op==='preview')return JSON.parse(JSON.stringify(shown));return {}};
    show=async()=>{};
    await reviewPanel({id:'STU-1',media:'animated'});
    const p=app.children[app.children.length-1];
    const walk=x=>[x,...x.children.flatMap(walk)];
    const nodes=walk(p),approve=nodes.find(x=>x.textContent==='Одобрить'),img=nodes.find(x=>x.tagName==='IMG');
    if(!approve.disabled||!img.src.includes('sha256='+shown.sha256))throw Error('verdict enabled before pinned media load');
    await approve.click();if(sent.some(x=>x.op==='review'))throw Error('unseen media reviewed');
    img.onload();
    shown={...shown,version:5,sha256:'b'.repeat(64),files:[{media_path:'out/Y.png',sha256:'b'.repeat(64)}]};
    current='STU-other';await approve.click();
    const review=sent.find(x=>x.op==='review').args;
    if(review.file!=='out/X.png'||review.sha256!=='a'.repeat(64)||review.version!==4||review.order!=='STU-1'||review.stage!=='image')throw Error('verdict identity was refreshed at click time');
    img.onerror();if(!approve.disabled)throw Error('failed preview permits verdict');
    if(sent.filter(x=>x.op==='preview').length!==1)throw Error('verdict fetched a different preview');
    const refresh=nodes.find(x=>x.textContent==='Обновить просмотр образца');await refresh.click();
    const fresh=walk(p).find(x=>x.tagName==='IMG');
    if(!fresh.src.includes('out%2FY.png'))throw Error('explicit refresh did not display new artifact');
    const mediaFailures=[];
    for(const suffix of ['MP4','PNG','mp4','png','Mp4','PnG']){
      const path='out/RESULT.'+suffix,video=suffix.toLowerCase()==='mp4';
      shown={order:'STU-1',version:4,stage:'video',sha256:'c'.repeat(64),files:[{media_path:path,sha256:'c'.repeat(64)}]};
      api=async(op,args)=>{sent.push({op,args});return op==='gallery'?{files:[path],albums:[]}:JSON.parse(JSON.stringify(shown))};
      app.replaceChildren();await reviewPanel({id:'STU-1',media:'static'});
      const nodes=walk(app),media=nodes.find(x=>['IMG','VIDEO'].includes(x.tagName));
      const verdicts=nodes.filter(x=>['Одобрить','Переделать','Отклонить'].includes(x.textContent));
      if(media.tagName!==(video?'VIDEO':'IMG'))mediaFailures.push('review '+suffix+' rendered as '+media.tagName);
      if(verdicts.length!==3||verdicts.some(x=>!x.disabled))throw Error('verdict enabled before '+suffix+' load');
      if(video&&media.onloadeddata)media.onloadeddata();
      if(!video&&media.onload)media.onload();
      if(verdicts.some(x=>x.disabled))mediaFailures.push('loaded '+suffix+' keeps verdicts disabled');
      if(!media.src.includes(encodeURIComponent(path))||!media.src.includes('sha256='+shown.sha256))throw Error('uppercase path/SHA altered');
      media.onerror();if(verdicts.some(x=>!x.disabled))throw Error('failed '+suffix+' permits verdict');
      app.replaceChildren();await gallery({id:'STU-1'});
      const item=walk(app).find(x=>['IMG','VIDEO'].includes(x.tagName));
      if(item.tagName!==(video?'VIDEO':'IMG'))mediaFailures.push('gallery '+suffix+' rendered as '+item.tagName);
      if(item.src!=='/media?path='+encodeURIComponent(path))throw Error('gallery path altered');
    }
    if(mediaFailures.length)throw Error(mediaFailures.join('; '));
  })()`,ctx);
  console.log('PASS: shipped UI syntax, unknown double click, journal block, text DOM, pinned preview, stale verdict, case-insensitive review and gallery media');
})().catch(e=>{console.error(e);process.exitCode=1});
