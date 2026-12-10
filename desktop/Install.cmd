@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "ICEBERG_EXIT=%errorlevel%"
if "%~1"=="" pause
exit /b %ICEBERG_EXIT%
