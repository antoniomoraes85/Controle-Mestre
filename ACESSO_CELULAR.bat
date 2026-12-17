@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "CONTROLE_MESTRE_DB=%LOCALAPPDATA%\ControleMestre\dados\controle_mestre.db"
cd /d "%LOCALAPPDATA%\ControleMestre\app" || exit /b 1
if not exist "%CONTROLE_MESTRE_DB%" (
  echo Abra primeiro o Controle Mestre no computador.
  pause
  exit /b 1
)
py -3 -c "import openpyxl" >nul 2>&1
if errorlevel 1 (
  python -u mobile.py
) else (
  py -3 -u mobile.py
)
pause
