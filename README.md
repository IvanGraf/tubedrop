<div align="center">

<img src="extension/icons/icon128.png" alt="TubeDrop Local icon" width="112" height="112">

# TubeDrop Local

**Two buttons. Local downloads. No external downloader service.**

![Version](https://img.shields.io/badge/version-1.4.3-blue)
![Platforms](https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20(beta)-informational)
![License](https://img.shields.io/badge/license-MIT-green)
[![Offline tests](https://github.com/IvanGraf/tubedrop-local/actions/workflows/tests.yml/badge.svg)](https://github.com/IvanGraf/tubedrop-local/actions/workflows/tests.yml)

[English](#overview) · [Русский](README.ru.md) · [Download / Скачать](https://github.com/IvanGraf/tubedrop-local/releases/latest)

</div>

## Overview

TubeDrop Local is an unofficial Chromium browser extension with a local native-messaging helper for saving permitted YouTube media. It adds two buttons beneath a video: **MP3** and **MP4**. No downloader account, external API key, or separate downloader server is required. The helper uses yt-dlp and FFmpeg on your computer.

- MP3 VBR V0 with embedded cover art and metadata; MP3 requires lossy conversion of the available source audio.
- MP4 up to the selected resolution (360p to 2160p, default 1080p), no additional video encoding or upscaling. H.264/AAC compatibility is preferred at comparable parameters; higher resolutions may use VP9, AV1 or Opus. Actual quality depends on available formats.
- Separate audio and video output folders; clean filenames and collision-safe numbering on supported filesystems.
- Select individual entries in loaded playlists, including Watch Later; recommendations are excluded. Audio and video queues can run simultaneously.
- Local cache, transfer progress, optional aria2 acceleration for supported HTTP downloads.

> **Status:** the maintainer reports successful operation on Ubuntu with version 1.4.3. Linux offline tests and mocked Chromium UI tests pass. Windows 10/11 installation and the full native-messaging browser smoke test are not verified; Windows support is beta. The UI is currently Russian. This project is not affiliated with YouTube or Google.

## Download

Open [Releases](https://github.com/IvanGraf/tubedrop-local/releases/latest) and download the versioned ZIP asset, then extract the entire archive. Alternatively, use **Code → Download ZIP** to get the repository source. Review the installer before running it. Do not run installers from inside an archive.

## Ubuntu / Debian

From the extracted project directory, run as your normal user (not as root):

```bash
bash install.sh
```

The installer uses apt for system dependencies and installs yt-dlp in an isolated Python environment under `~/.local/share/tubedrop-local`. A supported JavaScript runtime (Node.js 22+ or Deno 2.3+) is required. If the installed Node.js is too old, install [Deno](https://docs.deno.com/runtime/getting_started/installation/) and rerun the installer. To enable optional accelerated MP4 transfers, run `sudo apt install aria2`.

Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked**, and choose the installed folder:

```text
~/.local/share/tubedrop-local/extension
```

For Edge use `edge://extensions`; for Brave use `brave://extensions`. Snap/Flatpak browser builds may restrict native messaging. Prefer a regular package when possible. Reload YouTube and use the extension popup to check the native connection.

## Windows 10/11 (beta)

1. Extract the ZIP and run `install-windows.bat`.
2. The installer uses Microsoft WinGet when needed to install Python, FFmpeg and Deno. If WinGet is not available, install these dependencies manually and rerun. Do not disable antivirus or system protections. The PowerShell execution-policy option applies to the installer process, not a permanent system policy change.
3. In `chrome://extensions`, `edge://extensions` or `brave://extensions`, enable developer mode and select **Load unpacked**. Enter the installed path in the folder picker:

```text
%LOCALAPPDATA%\TubeDropLocal\extension
```

4. Reload YouTube and check the connection in the extension popup.

If installation fails, report the exact error and Windows/browser version in [Issues](https://github.com/IvanGraf/tubedrop-local/issues), without posting personal paths or credentials. The Windows installer has not been tested on a real Windows system.

## Use and update

Click the browser toolbar icon to set the maximum video resolution and separate absolute paths for MP3 and MP4. Empty paths use the system Downloads/TubeDrop folder. For playlists, scroll to load all desired entries, select MP3 or MP4, then check only the entries you want. At most 500 loaded entries per batch are supported. Entries whose playlist membership cannot be confirmed are omitted. Private, restricted, DRM-protected and live content may be unavailable; DRM and live downloads are not supported.

For an update on Linux, extract a new release into a separate directory and run `bash upgrade.sh` after all transfers have finished. On Windows, run the new `install-windows.bat`. Reload the extension and all open YouTube tabs once. Existing settings and downloaded files are preserved by ordinary updates. To update yt-dlp alone on Linux, run `bash ~/.local/share/tubedrop-local/update.sh`; on Windows use `update-windows.bat` from the installed app directory.

To uninstall, use `uninstall.sh` or `uninstall-windows.bat`, then remove the extension in your browser. The Linux uninstall script removes the local application directory; the Windows script unregisters the helper and leaves local application files. Media in normal download directories is not removed. Keep media outside the application directory.

See [the Russian guide](README.ru.md) for detailed limitations, cache behavior and troubleshooting.

## Development and testing

```bash
python3 -m unittest discover -s tests -p test_host.py
node tests/test_background.cjs
node tests/test_content.cjs
```

FFmpeg and ffprobe are needed for the real cover/audio-stream hash test. Optional offline Chromium UI test (requires Playwright and a Chromium executable on PATH):

```bash
python3 tests/playlist_ui_smoke.py
```

`tests/browser_smoke.py` is a separate native-messaging integration test with mock media. It has not been confirmed in the release build's environment. CI tests are offline and do not download YouTube content or certify Windows installation.

## Privacy and security

The extension uses storage, native messaging and access to `www.youtube.com`. Settings are stored in the browser profile. Video IDs and output settings are sent to the local helper; it contacts YouTube via yt-dlp to fetch media. The project does not request browser cookies, credentials or an external download API. Package installation and dependency updates contact their respective repositories. Local cache files record filenames and video IDs. The manifest `key` is a public key used to keep the unpacked extension ID stable, not a secret signing key. Install only trusted copies of the extension and helper. See [SECURITY.md](SECURITY.md).

Use only for media you are authorized to download, in accordance with applicable rights and service terms. TubeDrop is not a DRM bypass tool. Do not redistribute other people's media without permission.

## License and dependencies

Project source code: [MIT](LICENSE). Third-party software is installed separately and follows its own licensing: [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/), [Deno](https://deno.com/), [Node.js](https://nodejs.org/), [aria2](https://github.com/aria2/aria2). No third-party executable binaries are bundled.
