@echo off
cd /d "%~dp0.."
set MAMA_DATA_DIR=C:\MamaMurliwala_Data

if exist "%~dp0..\backend\.venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0..\backend\.venv\Scripts\python.exe"
) else (
    set "PY_CMD=python"
)

start /B "" "%PY_CMD%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir "%~dp0..\backend"
cd /d "%~dp0..\frontend"
start /B "" cmd /c "npm run start -- -H 127.0.0.1 -p 3000"
