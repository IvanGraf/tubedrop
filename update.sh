#!/usr/bin/env bash
set -euo pipefail
APP="$HOME/.local/share/tubedrop-local"
"$APP/venv/bin/python" -m pip install --upgrade 'yt-dlp[default]'
"$APP/venv/bin/yt-dlp" --version
