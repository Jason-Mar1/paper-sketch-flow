@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 (
    python quickstart.py --setup
) else (
    py -3 quickstart.py --setup
)
if errorlevel 1 (
    echo Check for Python 3.10+ and internet access for the first install.
    pause
    exit /b 1
)
echo Outputs are in the preview folder.
pause
