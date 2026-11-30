'use strict';
const HOST = 'local.tubedrop.downloader';
const jobs = new Map();
const validId = id => typeof id === 'string' && /^[A-Za-z0-9_-]{11}$/.test(id);
const modes = new Set(['mp3','mp4']);
// sender.url can be the original document URL after YouTube SPA navigation.
function isYoutube(sender) {
  try { return !!sender.tab && sender.frameId === 0 && new URL(sender.url).origin === 'https://www.youtube.com'; } catch { return false; }
}
const validList = id => typeof id === 'string' && /^list:[A-Za-z0-9_-]{1,100}$/.test(id);
function snapshot(j) { if (!j) return null; const {port, ...rest} = j; return rest; }
const key = (id, mode) => `${id}:${mode}`;
function start(id, mode, options={}, ids=null) {
  const active=[...jobs.values()].filter(j=>j.active);
  if (active.some(j=>j.mode===mode && (ids || j.batch))) return {ok:false,error:"Дождитесь окончания очереди этого формата."};
  if ([...jobs.values()].filter(j => j.active).length >= 3) return {ok:false,error:'Одновременно разрешено до 3 загрузок.'};
  if (jobs.get(key(id,mode))?.active) return {ok:false,error:'Этот формат уже загружается.'};
  if (jobs.size >= 100) for (const [k,v] of jobs) { if (!v.active) jobs.delete(k); if (jobs.size < 100) break; }
  let port;
  try { port = chrome.runtime.connectNative(HOST); } catch (e) { return {ok:false,error:String(e)}; }
  const j = {id,mode,batch:!!ids,active:true,state:'starting',percent:0,message:'Подключение к локальному загрузчику…',port};
  jobs.set(key(id,mode),j);
  port.onMessage.addListener(m => {
    if (!j.active || !m || typeof m !== 'object') return;
    if (m.type === 'progress') { j.state='downloading'; j.percent=Number.isFinite(m.percent)?Math.max(0,Math.min(100,m.percent)):null; j.message=m.message || 'Загрузка…'; }
    else if (m.type === 'status') { j.state='processing'; j.percent=null; j.message=m.message || 'Обработка…'; }
    else if (m.type === 'done' || m.type === 'error') { j.active=false; j.state=m.type; j.percent=m.type==='done'?100:null; j.message=m.message || ''; j.file=m.file || ''; try { port.disconnect(); } catch {} }
  });
  port.onDisconnect.addListener(() => { const error=chrome.runtime.lastError?.message; if (j.active) { j.active=false; j.state='error'; j.percent=null; j.message=error || 'Локальный процесс завершился без результата.'; } });
  try { port.postMessage(ids?{action:'batch',ids,mode,...options}:{action:'download',id,mode,...options}); } catch(e) { j.active=false; j.state='error'; j.message=String(e); try{port.disconnect();}catch{} }
  return {ok:true,job:snapshot(j)};
}
chrome.runtime.onMessage.addListener((m,sender,reply) => {
  if (!m || typeof m !== 'object') return;
  if (m.action === 'ping' && sender.url === chrome.runtime.getURL('popup.html')) {
    chrome.runtime.sendNativeMessage(HOST,{action:'ping'},r=>{ const err=chrome.runtime.lastError; reply(err?{ok:false,error:err.message}:r || {ok:false,error:'Нет ответа'}); }); return true;
  }
  if ((!validId(m.id) && !validList(m.id)) || !isYoutube(sender)) { reply({ok:false,error:'Откройте страницу видео YouTube.'}); return; }
  if (m.action === 'status' && modes.has(m.mode)) reply({ok:true,job:snapshot(jobs.get(key(m.id,m.mode)))});
  else if (m.action === 'download' && modes.has(m.mode) && (validId(m.id) || (validList(m.id) && Array.isArray(m.ids) && m.ids.length>=1 && m.ids.length<=500 && m.ids.every(validId)))) {
    const options={quality:m.quality??1080,folder:m.folder??''};
    reply(start(m.id,m.mode,options,validList(m.id)?[...new Set(m.ids)]:null));
  }
  else reply({ok:false,error:'Неизвестная команда.'});
});
