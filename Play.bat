@echo off
setlocal
cd /d "%~dp0" || goto fail
echo Starting Bogue...
if not exist "bogue.py" goto missing
set "gamepy=.venv\Scripts\python.exe"
if not exist "%gamepy%" goto setup
"%gamepy%" -c "import sys; sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if not errorlevel 1 goto check
:setup
echo Looking for Python...
for %%V in (3.13 3.12 3.14 3.11 3.10 3) do (
    py -%%V -c "import venv,sys; sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
    if not errorlevel 1 (
        set "runtime=py -%%V"
        goto create
    )
)
python -c "import venv,sys; sys.exit(sys.version_info[:2] < (3,10))" >nul 2>&1
if errorlevel 1 goto nopython
set "runtime=python"
:create
echo Setting up Bogue with %runtime% ...
%runtime% -m venv .venv
if errorlevel 1 goto fail
:check
"%gamepy%" --version
"%gamepy%" -c "import pygame; from pygame._sdl2 import controller; assert pygame.version.ver=='2.5.8'" >nul 2>&1
if not errorlevel 1 goto play
echo Installing pygame-ce. This step needs internet access.
"%gamepy%" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
:play
echo Opening game window...
set "entry=bogue.py"
if /i "%~1"=="simulator" set "entry=simulator.py"
"%gamepy%" -u -X faulthandler "%entry%"
if not "%errorlevel%"=="0" goto fail
exit /b 0
:missing
echo Missing bogue.py. Run git pull in the Bogue folder.
goto fail
:nopython
echo Python 3.10 or newer could not be found.
echo Install 64-bit Python 3.13 from https://www.python.org/downloads/windows/
echo Select Add Python to PATH and reopen Play.bat.
:fail
echo Bogue could not start. Please copy the messages above.
pause
exit /b 1
