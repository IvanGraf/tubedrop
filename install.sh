#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -ne 0 ]] || { echo 'Не запускайте весь скрипт через sudo.'; exit 1; }
SRC="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP="$HOME/.local/share/tubedrop-local"
if [[ "$SRC" != "$APP" ]]; then
  mkdir -p "$APP/extension" "$APP/host"
  cp -a "$SRC/extension/." "$APP/extension/"
  cp -a "$SRC/host/." "$APP/host/"
  cp "$SRC/install.sh" "$SRC/upgrade.sh" "$SRC/update.sh" "$SRC/uninstall.sh" "$SRC/README.md" "$APP/"
fi
chmod +x "$APP/host/host.py" "$APP/"*.sh
sudo apt-get update
sudo apt-get install -y python3-venv ffmpeg nodejs xdg-user-dirs
python3 -m venv "$APP/venv"
"$APP/venv/bin/python" -m pip install --upgrade 'yt-dlp[default]'
/usr/bin/python3 - "$APP" <<'PY'
import json,sys
from pathlib import Path
app=Path(sys.argv[1]); home=Path.home(); name='local.tubedrop.downloader'
sys.path.insert(0,str(app/'host'))
import host
try: host.runtime()
except RuntimeError as exc: sys.exit(str(exc)+'\nИнструкция Deno: https://docs.deno.com/runtime/getting_started/installation/')
origin='chrome-extension://'+(app/'host/extension_id.txt').read_text().strip()+'/'
manifest={'name':name,'description':'TubeDrop Local','path':str(app/'host/host.py'),'type':'stdio','allowed_origins':[origin]}
for base in [home/'.config/google-chrome',home/'.config/chromium',home/'.config/google-chrome-beta',home/'.config/google-chrome-unstable',home/'.config/BraveSoftware/Brave-Browser',home/'.config/microsoft-edge',home/'snap/chromium/common/chromium',home/'snap/chromium/current/.config/chromium']:
    if 'snap' in base.parts and not base.exists(): continue
    d=base/'NativeMessagingHosts';d.mkdir(parents=True,exist_ok=True)
    (d/(name+'.json')).write_text(json.dumps(manifest,indent=2)+'\n')
print('\nУстановка завершена.\nПапка расширения: '+str(app/'extension')+'\nID: '+origin.split('/')[2])
PY
printf '\nОткройте chrome://extensions → Режим разработчика → Загрузить распакованное расширение.\n'
