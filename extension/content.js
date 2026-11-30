'use strict';
(() => {
  const ROOT='tubedrop-local-root', MODES=[['mp3','MP3'],['mp4','MP4 1080p']];
  let current=null, root=null, entries=new Map(), settings={quality:1080,folder:'',mp3Folder:null,mp4Folder:null}, picker=null;
  let stopped=false, observer=null, timer=null, scheduled=false;
  function alive(){try{return !!chrome.runtime?.id;}catch{return false;}}
  function invalidated(err){return !alive()||/extension context invalidated/i.test(String(err||''));}
  function stop(){
    if(stopped)return;stopped=true;closePicker();observer?.disconnect();if(timer!==null)clearInterval(timer);
    document.removeEventListener('yt-navigate-finish',schedule);window.removeEventListener('popstate',schedule);
    if(!root?.isConnected)return;
    for(const e of entries.values()){e.button.disabled=true;e.bar.hidden=true;e.status.textContent='';}
    const notice=document.createElement('span');notice.className='td-refresh-notice';notice.setAttribute('role','status');notice.textContent='Расширение обновлено. ';
    const link=document.createElement('a');link.href=location.href;link.textContent='Обновить вкладку';link.addEventListener('click',event=>{event.preventDefault();location.reload();});notice.append(link);root.append(notice);
  }
  function ready(){if(stopped)return false;if(!alive()){stop();return false;}return true;}
  if(!ready())return;
  const settingsReady=chrome.storage.local.get(settings).then(v=>{if(ready()){settings=v;refreshLabels();}}).catch(err=>{if(invalidated(err))stop();});
  chrome.storage.onChanged.addListener((changes,area)=>{if(ready()&&area==='local'){for(const k of ['quality','folder','mp3Folder','mp4Folder'])if(changes[k])settings[k]=changes[k].newValue??(k==='quality'?1080:k==='folder'?'':null);refreshLabels();}});
  function refreshLabels(){const e=entries.get('mp4');if(e){e.button.textContent='MP4 '+settings.quality+'p';e.button.setAttribute('aria-label','Скачать видео до '+settings.quality+'p');}}
  const validId=id=>/^[A-Za-z0-9_-]{11}$/.test(id||'');
  // Only direct rows of the actual playlist list; never scan all page links.
  function playlistItems(listId){
    const lists=[...document.querySelectorAll('ytd-playlist-video-list-renderer')].filter(el=>el.getClientRects().length);
    const candidates=[];
    for(const listEl of lists){
      const contents=listEl.querySelector(':scope > #contents');if(!contents)continue;
      const items=new Map();
      for(const item of contents.children){
        if(item.tagName!=='YTD-PLAYLIST-VIDEO-RENDERER'||!item.getClientRects().length)continue;
        const title=item.querySelector('a#video-title');
        for(const a of [title,item.querySelector('a#thumbnail')]){
          if(!a)continue;
          try{const u=new URL(a.href,location.href),id=u.searchParams.get('v');
            // Require explicit membership in the current list, including Watch Later (WL).
            if(u.origin!==new URL(location.href).origin||u.pathname!=='/watch'||!validId(id)||u.searchParams.get('list')!==listId)continue;
            if(!items.has(id))items.set(id,{id,title:title?.textContent.trim()||a.getAttribute('aria-label')||id});break;
          }catch{}
        }
      }
      if(items.size)candidates.push([...items.values()]);
    }
    return candidates.length===1?candidates[0]:[];
  }
  function closePicker(){if(picker)picker.finish(null);}
  function chooseItems(items,mode){
    closePicker();document.getElementById('tubedrop-picker')?.remove();
    return new Promise(resolve=>{
      const dialog=document.createElement('dialog');dialog.id='tubedrop-picker';dialog.setAttribute('aria-labelledby','td-picker-title');
      const title=document.createElement('h2');title.id='td-picker-title';title.textContent='Выберите ролики · '+(mode==='mp3'?'MP3':'MP4 '+settings.quality+'p');dialog.append(title);
      const info=document.createElement('p');info.textContent='Только подгруженные записи плейлиста. Рекомендации не включены.';dialog.append(info);
      const actions=document.createElement('div');actions.className='td-picker-actions';dialog.append(actions);
      const makeButton=(text,parent,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=text;b.addEventListener('click',fn);parent.append(b);return b;};
      const rows=document.createElement('div');rows.className='td-picker-rows';dialog.append(rows);
      const footer=document.createElement('div');footer.className='td-picker-actions';dialog.append(footer);
      const checks=[];let finished=false;
      const finish=value=>{if(finished)return;finished=true;if(picker?.dialog===dialog)picker=null;if(dialog.open)dialog.close();dialog.remove();resolve(value);};
      picker={dialog,finish};
      const selected=()=>checks.filter(x=>x.input.checked).map(x=>x.id);
      const update=()=>{const n=selected().length;submit.textContent=`Скачать (${n}/${items.length})`;submit.disabled=n===0;};
      const toggle=checked=>{for(const x of checks)x.input.checked=checked;update();};
      makeButton('Выбрать все',actions,()=>toggle(true));makeButton('Снять выбор',actions,()=>toggle(false));
      for(const [index,item] of items.entries()){
        const label=document.createElement('label'),input=document.createElement('input'),text=document.createElement('span');input.type='checkbox';input.checked=true;text.textContent=`${index+1}. ${item.title}`;label.append(input,text);rows.append(label);checks.push({id:item.id,input});input.addEventListener('change',update);
      }
      makeButton('Отмена',footer,()=>finish(null));const submit=makeButton('Скачать',footer,()=>finish(selected()));submit.className='td-picker-submit';update();
      dialog.addEventListener('cancel',e=>{e.preventDefault();finish(null);});dialog.addEventListener('close',()=>finish(null));document.body.append(dialog);
      try{dialog.showModal();}catch{finish(null);}
    });
  }
  const getId=()=>{ const u=new URL(location.href); const id=u.searchParams.get('v'),list=u.searchParams.get('list'); if(u.pathname==='/watch'&&validId(id))return id; if(u.pathname==='/playlist'&&/^[A-Za-z0-9_-]{1,100}$/.test(list||''))return 'list:'+list;return null; };
  function show(e,message,state='',percent=null,active=false) {
    e.status.textContent=message||''; e.status.dataset.state=state;
    e.bar.hidden=!active; if(active){if(Number.isFinite(percent))e.bar.value=percent;else e.bar.removeAttribute('value');}
    e.button.disabled=active||e.busy;
  }
  function apply(e,job){if(job)show(e,job.message,job.state,job.percent,job.active);}
  async function send(mode,e){
    if(!ready()||e.busy||e.selecting||e.button.disabled||!current)return;
    const id=getId();if(id!==current){mount();const next=entries.get(mode);if(next&&next!==e&&current===id)return send(mode,next);return;}
    e.selecting=true;let ids;
    try{
      await settingsReady;
      if(!ready()||id!==getId()||entries.get(mode)!==e)return;
      if(id.startsWith('list:')){
        const items=playlistItems(id.slice(5));if(!items.length){show(e,'Не удалось найти записи плейлиста. Прокрутите список или обновите страницу.','error');return;}
        if(items.length>500){show(e,'За один раз — не более 500 роликов.','error');return;}
        ids=await chooseItems(items,mode);if(!ids?.length||!ready()||id!==getId()||entries.get(mode)!==e)return;
      }
    }finally{e.selecting=false;}
    if(e.busy||e.button.disabled)return;
    const token=++e.request; e.busy=true; show(e,'Запуск…','starting',null,true);
    try{const r=await chrome.runtime.sendMessage({action:'download',id,mode,quality:settings.quality,folder:(mode==='mp3'?settings.mp3Folder:settings.mp4Folder)??settings.folder,...(ids?{ids}:{})});if(!ready()||id!==current||entries.get(mode)!==e||token!==e.request)return;e.busy=false;if(r?.ok)apply(e,r.job);else show(e,r?.error||'Не удалось запустить','error');}
    catch(err){if(invalidated(err)){stop();return;}if(id===current&&entries.get(mode)===e&&token===e.request){e.busy=false;show(e,String(err),'error');}}
  }
  function mount(){
    if(!ready())return;
    const id=getId();if(id!==current){closePicker();root?.remove();root=null;entries=new Map();current=id;}
    if(!id)return;
    if(root?.isConnected&&root.getClientRects().length)return;
    root?.remove();root=null;
    const visible=selector=>[...document.querySelectorAll(selector)].find(e=>e.getClientRects().length);
    const meta=visible('ytd-watch-metadata');const anchor=id.startsWith('list:')?(visible('ytd-playlist-header-renderer')||visible('ytd-playlist-sidebar-renderer')||visible('ytd-playlist-video-list-renderer')):meta?.querySelector('#top-row')||meta?.querySelector('#title');if(!anchor)return;
    document.getElementById(ROOT)?.remove();root=document.createElement('div');root.id=ROOT;root.dataset.tubedropVersion='1.4.3';
    const label=document.createElement('span');label.className='td-label';label.textContent=id.startsWith('list:')?'↓ TubeDrop · список':'↓ TubeDrop';root.append(label);entries=new Map();
    for(const [mode,title] of MODES){
      const wrap=document.createElement('div');wrap.className='td-format';
      const button=document.createElement('button');button.type='button';button.textContent=mode==='mp4'?'MP4 '+settings.quality+'p':title;button.setAttribute('aria-label',mode==='mp4'?'Скачать видео до '+settings.quality+'p':'Скачать MP3 с обложкой');button.dataset.mode=mode;wrap.append(button);
      const status=document.createElement('span');status.className='td-status';status.setAttribute('role','status');wrap.append(status);
      const bar=document.createElement('progress');bar.max=100;bar.hidden=true;bar.setAttribute('aria-label','Прогресс '+title);wrap.append(bar);
      const e={button,status,bar,busy:false,polling:false,request:0};entries.set(mode,e);button.addEventListener('click',()=>send(mode,e));root.append(wrap);
    }
    anchor.insertAdjacentElement(id.startsWith('list:')&&anchor.tagName==='YTD-PLAYLIST-VIDEO-LIST-RENDERER'?'beforebegin':'afterend',root);poll();
  }
  async function pollOne(mode,e,id){
    if(!ready()||e.busy||e.polling)return;const token=e.request;e.polling=true;
    try{const r=await chrome.runtime.sendMessage({action:'status',id,mode});if(ready()&&id===current&&entries.get(mode)===e&&token===e.request&&!e.busy&&r?.ok)apply(e,r.job);}catch(err){if(invalidated(err))stop();}finally{e.polling=false;}
  }
  function poll(){if(ready()&&current&&root?.isConnected)for(const [mode,e] of entries)pollOne(mode,e,current);}
  function schedule(){if(!ready()||scheduled)return;scheduled=true;requestAnimationFrame(()=>{scheduled=false;mount();});}
  observer=new MutationObserver(schedule);observer.observe(document.documentElement,{childList:true,subtree:true});document.addEventListener('yt-navigate-finish',schedule);window.addEventListener('popstate',schedule);timer=setInterval(()=>{mount();poll();},1200);mount();
})();
