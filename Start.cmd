@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where uv >nul 2>&1
    if errorlevel 1 (
        py -3.12 -m venv .venv
    ) else (
        uv venv --python 3.12 --seed .venv
    )
)
if not exist ".venv\Scripts\python.exe" goto failed
if not exist ".env" copy .env.example .env >nul
if not exist ".venv\ready" (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
    ".venv\Scripts\python.exe" -m unittest -v
    if errorlevel 1 goto failed
    echo ok > .venv\ready
)
echo Open http://127.0.0.1:8000 if the browser does not open automatically.
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup or startup failed. Check the error above and see README.md.
pause
exit /b 1
