"""Register a per-user Windows native messaging host; run from installed venv."""
import json, sys, winreg
from pathlib import Path
import host
BASE = Path(__file__).resolve().parent.parent
NAME = 'local.tubedrop.downloader'
KEYS = [r'Software\Google\Chrome',r'Software\Chromium',r'Software\Microsoft\Edge',r'Software\BraveSoftware\Brave-Browser']
def main():
    host.dependencies()
    launcher = BASE/'host'/'launch.bat'
    launcher.write_bytes(b'@echo off\r\n"%~dp0..\\venv\\Scripts\\python.exe" -u "%~dp0host.py" %*\r\n')
    manifest=BASE/'host'/(NAME+'.json')
    manifest.write_text(json.dumps({'name':NAME,'description':'TubeDrop Local','path':str(launcher),'type':'stdio','allowed_origins':['chrome-extension://'+(BASE/'host/extension_id.txt').read_text().strip()+'/']},ensure_ascii=True),encoding='utf-8')
    for key in KEYS:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key+r'\NativeMessagingHosts'+'\\'+NAME) as reg:
            winreg.SetValueEx(reg,'',0,winreg.REG_SZ,str(manifest))
if __name__=='__main__': main()
