@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1
chcp 65001 >nul
echo CONTROLE MESTRE - Feche a janela do servidor anterior antes de instalar.
set "CM_PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1 && set "CM_PY=py -3"
if not defined CM_PY (
  python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1 && set "CM_PY=python"
)
if not defined CM_PY (
  echo Instale Python 3.11 ou superior e tente novamente.
  pause
  exit /b 1
)
%CM_PY% -m pip install -r requirements-web.txt
if errorlevel 1 goto erro
%CM_PY% -u INSTALAR_CONTROLE_MESTRE.py
if errorlevel 1 goto erro
exit /b 0
:erro
echo Instalacao interrompida. Confira o erro acima.
pause
exit /b 1
