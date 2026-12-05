@echo off
set MAMA_DATA_DIR=C:\MamaMurliwala_Data
if not exist "%MAMA_DATA_DIR%" mkdir "%MAMA_DATA_DIR%"

cd /d "%~dp0..\backend"
if exist ".venv\Scripts\python.exe" (
    start /B "" cmd /c "".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "%MAMA_DATA_DIR%\backend.log" 2>&1"
) else (
    where python >nul 2>&1
    if not errorlevel 1 (
        start /B "" cmd /c "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "%MAMA_DATA_DIR%\backend.log" 2>&1"
    ) else (
        start /B "" cmd /c "py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "%MAMA_DATA_DIR%\backend.log" 2>&1"
    )
)

cd /d "%~dp0..\frontend"
start /B "" cmd /c "npm run start -- -H 127.0.0.1 -p 3000 > "%MAMA_DATA_DIR%\frontend.log" 2>&1"
