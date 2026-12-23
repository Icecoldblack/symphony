@echo off
setlocal
title Symphony setup
pushd "%~dp0"
echo.
echo  Installs Symphony, a voice assistant that runs on this computer.
echo.
set "APPDIR=%LOCALAPPDATA%\Symphony"
if not exist "%APPDIR%" mkdir "%APPDIR%"
rem Share the folder's path with Linux
set "WSLENV=APPDIR/p"
{{PICK_LINUX}}
if defined DISTRO goto run
echo  I could not find Ubuntu or Debian in WSL.
echo  Open PowerShell and run:   wsl --install -d Ubuntu
echo  Set your Linux username and password, then run this file again.
goto end

:run
rem The second half of this file is a Linux script. Cut it out and run it.
wsl %DISTRO% -e bash -c "sed '1,/^#LINUX#/d' '%~nx0' > ~/symphony-setup.sh && bash ~/symphony-setup.sh 2>&1 | tee symphony-log.txt"
if not exist "%APPDIR%\installed.txt" goto end
del "%APPDIR%\installed.txt"
rem Put a start button on the desktop, and update the copy in the Startup folder if there is one.
powershell -NoProfile -Command "foreach ($k in 'Desktop','Startup') { $d = [Environment]::GetFolderPath($k); $o = Join-Path $d 'Hey-Jarvis.bat'; $n = Join-Path $d 'Hey-Symphony.bat'; if ($k -eq 'Desktop' -or (Test-Path $o) -or (Test-Path $n)) { Copy-Item (Join-Path $env:APPDIR 'Hey-Symphony.bat') $n -Force; if (Test-Path $o) { Remove-Item $o }; Write-Host \" Updated your $k copy.\" } }"
echo.
echo  FINISHED. Starting Symphony now. Wait for "Symphony is ready", then say Hey Symphony.
call "%APPDIR%\Hey-Symphony.bat"

:end
echo.
popd
pause
exit /b
