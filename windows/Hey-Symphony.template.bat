@echo off
rem Starts Symphony hidden in the background and keeps her running. Opening it again restarts her.
setlocal
title Hey Symphony
set "TRIES=0"
:find
{{PICK_LINUX}}
if defined DISTRO goto run
rem Linux can take a moment to be ready right after Windows starts, so try for about a minute.
set /a TRIES+=1
if %TRIES% geq 12 exit /b
ping -n 6 127.0.0.1 >nul
goto find
:run
set "SYMPHONY_DISTRO=%DISTRO%"
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process powershell.exe -WindowStyle Hidden -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File {0}{1}\Symphony\keeper.ps1{0}' -f [char]34, $env:LOCALAPPDATA)"
