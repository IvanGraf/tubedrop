#!/usr/bin/env bash
set -euo pipefail
SRC="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP="$HOME/.local/share/tubedrop-local"
[[ $EUID -ne 0 && -f "$APP/extension/manifest.json" && -x "$APP/venv/bin/yt-dlp" ]] || { echo 'Сначала установите TubeDrop через install.sh (без sudo).'; exit 1; }
cmp -s "$SRC/host/extension_id.txt" "$APP/host/extension_id.txt" || { echo 'ID расширения отличается, обновление остановлено.'; exit 1; }
BACKUP="$APP/backups/$(date +%Y%m%d-%H%M%S)-$$";mkdir -p "$BACKUP"
cp -a "$APP/extension" "$APP/host" "$APP/README.md" "$BACKUP/"
cp -a "$SRC/extension/." "$APP/extension/"
cp -a "$SRC/host/." "$APP/host/"
cp "$SRC/README.md" "$APP/README.md"
cp "$SRC/install.sh" "$SRC/upgrade.sh" "$SRC/update.sh" "$SRC/uninstall.sh" "$APP/"
chmod +x "$APP/host/host.py"
printf 'TubeDrop 1.4.3 установлен. Резервная копия: %s\nПерезагрузите расширение в chrome://extensions и ВСЕ открытые вкладки YouTube (Ctrl+Shift+R).\n' "$BACKUP"
