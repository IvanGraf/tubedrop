const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(require('node:path').join(__dirname,'../extension/content.js'),'utf8');
class Element {
  constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.dataset={};this.attrs={};this.isConnected=false;this.handlers={};this.textContent='';}
  append(e){this.children.push(e);e.connect(this.isConnected);}
  connect(v){this.isConnected=v;for(const e of this.children)e.connect(v);}
  setAttribute(k,v){this.attrs[k]=v;}
  removeAttribute(k){delete this.attrs[k];}
  getClientRects(){return this.isConnected?[{}]:[];}
  remove(){this.connect(false);}
  addEventListener(k,v){this.handlers[k]=v;}
  querySelector(){return anchor;}
  insertAdjacentElement(_,e){root=e;e.connect(true);}
}
let root,interval,cleared=false,disconnected=false,reloaded=false,requests=[],rejectDownload=false;
const anchor=new Element(),meta=new Element();anchor.connect(true);meta.connect(true);
const location={href:'https://www.youtube.com/watch?v=AbCdEf_123-',reload(){reloaded=true;}};
const events={};const document={documentElement:new Element(),querySelectorAll:s=>s==='ytd-watch-metadata'?[meta]:[],getElementById:()=>root?.isConnected?root:null,createElement:t=>new Element(t),addEventListener:(k,f)=>events[k]=f,removeEventListener:k=>delete events[k]};
const chrome={runtime:{id:'valid',sendMessage:async m=>{requests.push(m);if(rejectDownload&&m.action==='download')throw new Error('Extension context invalidated.');return {ok:true,job:null};}},storage:{local:{get:async v=>v},onChanged:{addListener(){}}}};
const window={addEventListener(){},removeEventListener(){}};
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
 vm.runInNewContext(source,{chrome,document,window,location,URL,MutationObserver:class{observe(){}disconnect(){disconnected=true;}},setInterval:f=>(interval=f,1),clearInterval:()=>{cleared=true;},requestAnimationFrame:f=>f(),confirm:()=>true});await settle();
 assert.equal(root.dataset.tubedropVersion,'1.4.3');
 for(const wrap of root.children.slice(1)){assert.equal(wrap.children[0].attrs.title,undefined);assert.ok(wrap.children[0].attrs['aria-label']);}
 // Click before SPA observer fires: use current URL and remount, rather than losing click.
 location.href='https://www.youtube.com/watch?v=12345678901';let old=root;await old.children[1].children[0].handlers.click();await settle();assert.notEqual(root,old);assert.equal(requests.filter(x=>x.action==='download').at(-1).id,'12345678901');
 // Invalidation thrown even when runtime.id still looks valid.
 rejectDownload=true;await root.children[2].children[0].handlers.click();await settle();assert.ok(cleared&&disconnected);assert.ok(root.children[1].children[0].disabled);assert.ok(root.children[2].children[0].disabled);assert.match(root.children.at(-1).textContent,/Расширение обновлено/);root.children.at(-1).children[0].handlers.click({preventDefault(){}});assert.ok(reloaded);
 let before=requests.length;interval();await settle();assert.equal(requests.length,before);
 console.log('PASS: no native tooltips; SPA click uses current video; invalidated context stops polling and offers refresh');
})().catch(err=>{console.error(err);process.exitCode=1;});
