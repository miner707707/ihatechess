@echo off
rem ============================================================
rem  Rebuild Ihatechess.exe (Windows). Double-click this file.
rem  Needs internet (downloads Python packages into .buildenv,
rem  which is deleted afterwards; "build.bat --keep-env" keeps it).
rem ============================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Building Ihatechess.exe

call :find_python
if not defined PY goto no_python
echo Using Python: %PY%

if not exist ".buildenv\Scripts\python.exe" "%PY%" -m venv .buildenv || goto failed
".buildenv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto failed
".buildenv\Scripts\python.exe" -m PyInstaller --noconfirm --clean Ihatechess.spec || goto failed
copy /y "dist\Ihatechess.exe" "Ihatechess.exe" >nul || goto failed
rmdir /s /q build dist 2>nul
if /i not "%~1"=="--keep-env" rmdir /s /q .buildenv 2>nul
echo.
echo Done: Ihatechess.exe is in this folder. Double-click it to start.
pause
exit /b 0

rem ------------------------------------------------------------ helpers (same as Start Ihatechess.bat)
:find_python
set "PY="
for /f "delims=" %%E in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do call :try_python "%%E"
if defined PY exit /b 0
for /f "delims=" %%E in ('where python 2^>nul') do call :try_python "%%E"
if defined PY exit /b 0
for %%V in (313 312 311) do call :try_python "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
exit /b 0

:try_python
if defined PY exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=%~1"
exit /b 0


:no_python
echo Python 3.11 or newer is needed to build. Opening the download page:
echo tick "Add python.exe to PATH" when installing, then run build.bat again.
start "" "https://www.python.org/downloads/windows/"
pause
exit /b 1

:failed
echo.
echo The build stopped (see the messages above). Check your internet connection and try again.
pause
exit /b 1
