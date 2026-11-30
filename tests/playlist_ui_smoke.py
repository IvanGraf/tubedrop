"""Offline DOM integration with real Chromium, mocked extension API (no YouTube requests)."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil
ROOT=Path(__file__).resolve().parents[1]
JS=(ROOT/'extension/content.js').read_text()
POPUP=(ROOT/'extension/popup.js').read_text()
HTML=(ROOT/'extension/popup.html').read_text().replace('<script src="popup.js"></script>','')
mock='''window.requests=[];window.saved={quality:1080,folder:'/old'};window.listeners=[];window.chrome={runtime:{id:'valid',sendMessage:async m=>{requests.push(m);return {ok:true,job:{message:'Готово',state:'done',active:false,percent:100}};}},storage:{local:{get:async defaults=>({...defaults,...window.saved}),set:async v=>{Object.assign(window.saved,v);}},onChanged:{addListener:f=>listeners.push(f)}}};'''
# Chromium uses a simulated playlist including recommendations with identical renderer names.
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
    try:
        page=browser.new_page()
        page.set_default_timeout(4000);page.on("pageerror",lambda e:print("PAGEERROR",e,flush=True))
        page.set_content('<html><base href="https://www.youtube.com/"><style>ytd-playlist-video-renderer,ytd-playlist-video-list-renderer,ytd-playlist-header-renderer,ytd-watch-metadata{display:block}</style><body><main></main></body></html>');page.evaluate(mock)
        page.evaluate("window.testLocation={href:'https://www.youtube.com/playlist?list=WL'}")
        page.evaluate('''document.querySelector('main').innerHTML=`<ytd-playlist-header-renderer>Watch later</ytd-playlist-header-renderer><ytd-playlist-video-list-renderer><div id="contents"><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678901&list=WL">First</a></ytd-playlist-video-renderer><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678902&list=WL">Second</a></ytd-playlist-video-renderer><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678901&list=WL">Duplicate</a></ytd-playlist-video-renderer><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678903">Recommendation inside</a></ytd-playlist-video-renderer><ytd-item-section-renderer><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678904&list=WL">Nested recommendation</a></ytd-playlist-video-renderer></ytd-item-section-renderer></div></ytd-playlist-video-list-renderer><ytd-playlist-video-list-renderer><div id="contents"><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678905&list=OTHER">Other list</a></ytd-playlist-video-renderer></div></ytd-playlist-video-list-renderer><ytd-playlist-video-renderer><a id="video-title" href="/watch?v=12345678906&list=WL">Outside</a></ytd-playlist-video-renderer>`''')
        page.add_script_tag(content="{const location=window.testLocation;"+JS+"}");page.locator('button[data-mode=mp3]').click();dlg=page.locator('#tubedrop-picker');dlg.wait_for();assert dlg.locator('input').count()==2
        assert dlg.locator('label').all_text_contents()==['1. First','2. Second']
        dlg.get_by_text('Снять выбор',exact=True).click();assert dlg.locator('.td-picker-submit').is_disabled();dlg.get_by_text('Выбрать все',exact=True).click();dlg.locator('input').nth(1).uncheck();dlg.locator('.td-picker-submit').click();page.wait_for_function("requests.some(x=>x.action==='download')")
        req=page.evaluate("requests.filter(x=>x.action==='download').at(-1)");assert req['ids']==['12345678901'] and req['folder']=='/old'
        page.evaluate("listeners.forEach(f=>f({mp3Folder:{newValue:'/audio'},mp4Folder:{newValue:'/video'},quality:{newValue:2160}},'local'))")
        page.locator('button[data-mode=mp4]').click();dlg.wait_for();assert '2160p' in dlg.locator('h2').inner_text();dlg.locator('.td-picker-submit').click();page.wait_for_function("requests.filter(x=>x.action==='download').length===2")
        req=page.evaluate("requests.filter(x=>x.action==='download').at(-1)");assert req['ids']==['12345678901','12345678902'] and req['folder']=='/video' and req['quality']==2160
        page.locator('button[data-mode=mp3]').click();dlg.wait_for();page.keyboard.press('Escape');assert dlg.count()==0;assert page.evaluate("requests.filter(x=>x.action==='download').length") == 2
        page.locator('button[data-mode=mp3]').click();dlg.wait_for();page.evaluate("testLocation.href='https://www.youtube.com/watch?v=12345678901';document.querySelector('main').innerHTML='<ytd-watch-metadata><div id=top-row>Video</div></ytd-watch-metadata>';document.dispatchEvent(new Event('yt-navigate-finish'))");dlg.wait_for(state='detached');page.locator('button[data-mode=mp3]').click();page.wait_for_function("requests.filter(x=>x.action==='download').length===3");assert page.evaluate("requests.filter(x=>x.action==='download').at(-1).folder")=='/audio'
        print('PASS: playlist scope, membership, dedup, checkbox selection, cancel, SPA navigation, folder routing, legacy fallback')
        popup=browser.new_page();popup.set_default_timeout(4000);popup.set_content(HTML);popup.evaluate(mock);popup.add_script_tag(content=POPUP);popup.wait_for_function("document.querySelector('#mp3Folder').value==='/old'");assert popup.locator('#mp4Folder').input_value()=='/old'
        popup.locator('#mp3Folder').fill('/audio');popup.locator('#mp4Folder').fill('D:\\Video');popup.locator('#save').click();popup.wait_for_function("window.saved.mp4Folder==='D:\\\\Video'");assert popup.evaluate('window.saved.mp3Folder')=='/audio'
        popup.locator('#mp4Folder').fill('relative');popup.locator('#save').click();assert 'абсолютный' in popup.locator('#saved').inner_text();assert popup.evaluate('window.saved.mp4Folder')=='D:\\Video'
        popup.locator('#reset').click();popup.wait_for_function("window.saved.mp3Folder==='' && window.saved.mp4Folder==='' && window.saved.quality===1080")
        print('PASS: popup legacy migration, independent Linux/Windows paths, invalid path rejection, reset')
    finally:browser.close()
