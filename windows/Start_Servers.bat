@echo off
set MAMA_DATA_DIR=C:\MamaMurliwala_Data
if not exist "%MAMA_DATA_DIR%" mkdir "%MAMA_DATA_DIR%"

cd /d "%~dp0..\backend"
if exist ".venv\Scripts\python.exe" (
    start /B "" ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) else (
    where python >nul 2>&1
    if not errorlevel 1 (
        start /B "" python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    ) else (
        start /B "" py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    )
)

cd /d "%~dp0..\frontend"
start /B "" npm run start -- -H 127.0.0.1 -p 3000
