@echo off
rem Starts Symphony hidden in the background.
setlocal
title Hey Symphony
{{PICK_LINUX}}
:run
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process wsl.exe -WindowStyle Hidden -ArgumentList '%DISTRO% --cd ~ -e bash .symphony/run.sh'"
