@echo off
chcp 65001 > nul
cd /d "%~dp0"

where python > nul 2>&1
if %errorlevel% == 0 (
    python windows_receiver.py %*
    goto :end
)

where py > nul 2>&1
if %errorlevel% == 0 (
    py -3 windows_receiver.py %*
    goto :end
)

echo [エラー] Python 3 が見つかりませんでした。Python をインストールしてください。

:end
pause
