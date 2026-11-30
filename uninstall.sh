#!/usr/bin/env bash
set -euo pipefail
for base in "$HOME/.config/google-chrome" "$HOME/.config/chromium" "$HOME/.config/google-chrome-beta" "$HOME/.config/google-chrome-unstable" "$HOME/.config/BraveSoftware/Brave-Browser" "$HOME/.config/microsoft-edge" "$HOME/snap/chromium/common/chromium" "$HOME/snap/chromium/current/.config/chromium"; do
  rm -f -- "$base/NativeMessagingHosts/local.tubedrop.downloader.json"
done
rm -rf -- "$HOME/.local/share/tubedrop-local"
echo 'Локальная программа удалена. Удалите расширение в chrome://extensions. Загруженные файлы не затронуты.'
