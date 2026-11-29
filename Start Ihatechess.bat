@echo off
rem ============================================================
rem  Ihatechess - double-click to start (Windows)
rem  First start: installs everything it needs (a few minutes).
rem  Later starts: opens the app straight away.
rem ============================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Ihatechess

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
set "VENV_PYW=%~dp0.venv\Scripts\pythonw.exe"

rem Already set up in this folder? (If the folder was moved, set up again.)
set "OKPATH="
if exist "%~dp0.venv\setup-ok" set /p OKPATH=<"%~dp0.venv\setup-ok"
if /i "%OKPATH%"=="%~dp0" if exist "%VENV_PYW%" goto launch
if exist "%~dp0.venv" rd /s /q "%~dp0.venv"

echo.
echo   Ihatechess - first-time setup
echo   ---------------------------------------
echo   This downloads what the app needs. It takes a few minutes
echo   and only happens once. Please keep this window open.
echo.

call :find_python
if defined PY goto have_python

echo   Python was not found. Installing it now (this can take a minute)...
where winget >nul 2>nul
if errorlevel 1 goto no_python
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
call :find_python
if not defined PY goto no_python

:have_python
echo   Using Python: %PY%
echo.
echo   [1/3] Creating a private folder for the app's libraries...
"%PY%" -m venv "%~dp0.venv"
if errorlevel 1 goto setup_failed
echo   [2/3] Downloading libraries (Qt, OpenCV, chess tools)...
"%VENV_PY%" -m pip install --upgrade pip --quiet --disable-pip-version-check
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt" --quiet --disable-pip-version-check
if errorlevel 1 goto setup_failed
"%VENV_PY%" -m pip install -e "%~dp0." --no-deps --quiet --disable-pip-version-check
if errorlevel 1 goto setup_failed
echo   [3/3] Checking the installation...
"%VENV_PY%" -c "import chessvision.ui.app"
if errorlevel 1 goto setup_failed
echo %~dp0>"%~dp0.venv\setup-ok"
set "ICON=%~dp0assets\app_icon.ico"
if exist "%~dp0assets\brand\app_icon.ico" set "ICON=%~dp0assets\brand\app_icon.ico"
call :make_shortcut
echo.
echo   Done! A "Ihatechess" shortcut was added to your Desktop.
echo   Starting the app...
timeout /t 3 >nul

:launch
start "" "%VENV_PYW%" -m chessvision
exit /b 0

rem ------------------------------------------------------------ helpers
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

:make_shortcut
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Ihatechess.lnk'); $s.TargetPath='%VENV_PYW%'; $s.Arguments='-m chessvision'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%ICON%'; $s.Save()" >nul 2>nul
exit /b 0

:no_python
echo.
echo   Could not install Python automatically.
echo   A download page will open now:
echo     1. Click the big yellow "Download Python" button and run it.
echo     2. IMPORTANT: tick "Add python.exe to PATH" on the first screen.
echo     3. When it finishes, double-click "Start Ihatechess" again.
echo.
start "" "https://www.python.org/downloads/windows/"
pause
exit /b 1

:setup_failed
echo.
echo   Setup did not finish. The most common reason is no internet
echo   connection. Check it, then double-click "Start Ihatechess" again.
echo   (If it keeps failing, send a screenshot of this window.)
echo.
pause
exit /b 1
