@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Kallubi AI Hub v1.0.0
set "PORT=%HUB_PORT%"
if "%PORT%"=="" set "PORT=3090"

set "PYCMD="
py -3 -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"
if defined PYCMD goto :found_py
python -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>&1
if not errorlevel 1 set "PYCMD=python"
if defined PYCMD goto :found_py
python3 -c "import sys; assert sys.version_info >= (3, 9)" >nul 2>&1
if not errorlevel 1 set "PYCMD=python3"
if defined PYCMD goto :found_py
goto :no_python

:no_python
echo.
echo [Kallubi AI Hub] Python 3.9+ wurde nicht gefunden.
echo [Kallubi AI Hub] Python 3.9+ was not found.
echo.
echo DE: Bitte Python installieren, z.B. im Terminal:
echo EN: Please install Python, e.g. in a terminal:
echo     winget install -e --id Python.Python.3.12
echo.
echo Oder / Or: https://www.python.org/downloads/
echo   Haken bei "Add Python to PATH" setzen / tick "Add Python to PATH".
echo Danach diese Datei erneut starten / Then run this file again.
echo.
pause
exit /b 1

:found_py
echo Starte Kallubi AI Hub v1.0.0 auf http://127.0.0.1:%PORT% ...
start "" /b cmd /c "timeout /t 2 /nobreak >nul & start "" http://127.0.0.1:%PORT%"
%PYCMD% hub_server.py
echo.
echo [Kallubi AI Hub] Server beendet / Server stopped.
pause
endlocal
