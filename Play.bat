@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -c "import pygame; assert pygame.version.ver=='2.5.8'" >nul 2>&1 || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" bogue.py || goto fail
exit /b 0
:fail
echo Check that Python 3.12 or 3.13 is installed and internet is available for setup.
pause
exit /b 1
