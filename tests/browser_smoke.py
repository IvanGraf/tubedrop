"""Offline Chromium integration; requires playwright, chromium, ffmpeg and Node 22+ or Deno."""
import json, os, shutil, tempfile, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
VID='AbCdEf_123-'; VID2='12345678901'
with tempfile.TemporaryDirectory() as d:
    home=Path(d)/'home'; home.mkdir(); app=home/'app'; app.mkdir()
    shutil.copytree(ROOT/'host',app/'host'); (app/'venv/bin').mkdir(parents=True)
    audio=Path(d)/'audio.mp3'; cover=Path(d)/'cover.jpg'; fixture=Path(d)/'fixture.mp3'
    subprocess.check_call(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=1','-c:a','libmp3lame',str(audio)])
    subprocess.check_call(['ffmpeg','-v','error','-f','lavfi','-i','color=c=red:s=64x64','-frames:v','1','-threads','1',str(cover)])
    subprocess.check_call(['ffmpeg','-v','error','-i',str(audio),'-i',str(cover),'-map','0:a','-map','1:v','-c','copy','-disposition:v','attached_pic',str(fixture)])
    exe=app/'venv/bin/yt-dlp';exe.write_text('''#!/usr/bin/python3
import sys, shutil
from pathlib import Path
if '--version' in sys.argv: print('mock-1');sys.exit(0)
id=sys.argv[-1].split('=')[-1]
p=Path(sys.argv[sys.argv.index('-P')+1])/f'Mock [{id}].mp3'
print('TD_PROGRESS:50%',flush=True)
shutil.copyfile('''+repr(str(fixture))+''',p)
print('TD_FILE:'+str(p),flush=True)
''');exe.chmod(0o700)
    extid=(ROOT/'host/extension_id.txt').read_text().strip()
    extension=Path(d)/'extension';shutil.copytree(ROOT/'extension',extension)
    for name in ('manifest.json','background.js'):
        f=extension/name;f.write_text(f.read_text().replace('https://www.youtube.com','http://localhost:8765').replace('http://localhost:8765/*','http://localhost/*'))
    config=home/'.config/chromium/NativeMessagingHosts';config.mkdir(parents=True)
    (config/'local.tubedrop.downloader.json').write_text(json.dumps({'name':'local.tubedrop.downloader','description':'test','path':str(app/'host/host.py'),'type':'stdio','allowed_origins':[f'chrome-extension://{extid}/']}))
    with sync_playwright() as pw:
        env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(home/'.config'))
        ctx=pw.chromium.launch_persistent_context(str(Path(d)/'profile'),executable_path=shutil.which('chromium'),headless=True,env=env,args=['--no-sandbox',f'--disable-extensions-except={extension}',f'--load-extension={extension}'])
        try:
            page=ctx.pages[0];page.route('http://localhost:8765/**',lambda r:r.fulfill(status=200,content_type='text/html',body='<html><body><main></main></body></html>'))
            page.goto('http://localhost:8765/')
            page.evaluate(f"history.pushState({{}},'', '/watch?v={VID}'); document.querySelector('main').innerHTML='<ytd-watch-metadata><div id=top-row>Mock</div></ytd-watch-metadata>'; document.dispatchEvent(new Event('yt-navigate-finish'))")
            page.locator('button[data-mode=mp3]').click(timeout=10000)
            page.locator('.td-status').filter(has_text='Готово').wait_for(timeout=15000)
            print('PASS: home → SPA → native host → mock yt-dlp → UI')
            popup=ctx.new_page();popup.goto(f'chrome-extension://{extid}/popup.html');popup.locator('#result').filter(has_text='Подключено').wait_for(timeout=15000)
            popup.locator('#quality').select_option('2160'); custom=Path(d)/'custom';popup.locator('#mp3Folder').fill(str(custom));popup.locator('#save').click();popup.locator('#saved').filter(has_text='сохранены').wait_for()
            page.locator('button[data-mode=mp4]').filter(has_text='2160p').wait_for(timeout=10000)
            page.evaluate(f"history.pushState({{}},'', '/playlist?list=WL'); document.querySelector('main').innerHTML='<ytd-playlist-header-renderer>Watch later</ytd-playlist-header-renderer><ytd-playlist-video-list-renderer><div id=contents><ytd-playlist-video-renderer><a id=video-title href=/watch?v={VID}&list=WL>first</a></ytd-playlist-video-renderer><ytd-playlist-video-renderer><a id=video-title href=/watch?v={VID2}&list=WL>second</a></ytd-playlist-video-renderer></div></ytd-playlist-video-list-renderer>'; document.dispatchEvent(new Event('yt-navigate-finish'))")
            page.locator('button[data-mode=mp3]').click(timeout=10000)
            page.locator('#tubedrop-picker .td-picker-submit').click(timeout=10000)
            page.locator('.td-status').filter(has_text='Готово: 2/2').wait_for(timeout=20000)
            assert len(list(custom.glob('*.mp3')))==2
            print('PASS: settings propagation, Watch Later playlist batch and custom output')
        finally:ctx.close()
