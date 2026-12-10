@echo off
setlocal
set "ICEBERG_PYTHON=%~dp0..\.venv\Scripts\pythonw.exe"
if not exist "%ICEBERG_PYTHON%" (
    echo Run Install.cmd in the desktop folder first.
    pause
    exit /b 1
)
set "PYTHONUTF8=1"
start "" "%ICEBERG_PYTHON%" "%~dp0iceberg_glass.pyw"
exit /b %errorlevel%
