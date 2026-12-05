@echo off
title Mama Murliwala - One-Time Windows Setup
cd /d "%~dp0.."

echo ========================================================
echo   MAMA MURLIWALA - WINDOWS DESKTOP SETUP
echo ========================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed! Please install Python 3.11+ from python.org and check "Add Python to PATH".
    pause
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed! Please install Node.js 18+ LTS from nodejs.org.
    pause
    exit /b 1
)

echo [1/4] Creating Data Folder: C:\MamaMurliwala_Data ...
if not exist "C:\MamaMurliwala_Data" mkdir "C:\MamaMurliwala_Data"

echo [2/4] Setting up Python Backend...
cd /d "%~dp0..\backend"
if not exist ".venv" python -m venv .venv
call ".venv\Scripts\activate.bat"
pip install --upgrade pip
pip install -r requirements.txt

echo [3/4] Setting up Frontend Production Build...
cd /d "%~dp0..\frontend"
call npm install
call npm run build

echo [4/4] Creating Desktop Shortcut "Mama Murliwala"...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Mama Murliwala.lnk'); $s.TargetPath = '%~dp0MamaMurliwala.vbs'; $s.WorkingDirectory = '%~dp0..'; $s.IconLocation = 'shell32.dll,21'; $s.Save()"

echo.
echo ========================================================
echo   SETUP COMPLETE!
echo   1. Desktop par "Mama Murliwala" shortcut ban gaya hai.
echo   2. Data folder: C:\MamaMurliwala_Data\attendance.db
echo   3. Ab bas Desktop icon par double-click karein!
echo ========================================================
pause
