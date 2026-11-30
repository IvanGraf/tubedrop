@echo off
setlocal
for %%K in ("Google\Chrome" "Chromium" "Microsoft\Edge" "BraveSoftware\Brave-Browser") do reg delete "HKCU\Software\%%~K\NativeMessagingHosts\local.tubedrop.downloader" /f >nul 2>nul
echo Native host unregistered. Remove the extension in your browser.
echo Files and settings are retained. To delete the app, remove %%LOCALAPPDATA%%\TubeDropLocal after closing this window.
pause
