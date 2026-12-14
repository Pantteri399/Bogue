@echo off
setlocal
set "SDL_JOYSTICK_HIDAPI_COMBINE_JOY_CONS=1"
call "%~dp0Play.bat"
