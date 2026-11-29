@echo off
setlocal
set "DIAHUB_APP=%~dp0dist\DiaHub-RGB-Alert\DiaHub-RGB-Alert.exe"
if not exist "%DIAHUB_APP%" (
    echo The application has not been built yet. See README.md for build instructions.
    pause
    exit /b 1
)
if not exist "%~dp0dist\DiaHub-RGB-Alert\_internal\" (
    echo The runtime folder is missing. Rebuild the application or restore its entire distribution folder.
    pause
    exit /b 1
)
start "" /D "%~dp0dist\DiaHub-RGB-Alert" "%DIAHUB_APP%"
