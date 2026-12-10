@echo off
setlocal
set "ICEBERG_PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%ICEBERG_PYTHON%" (
    echo Run Install.cmd in the desktop folder first.
    exit /b 1
)
set "PYTHONUTF8=1"
set "PYTHONHASHSEED=0"
set "MKL_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MPLBACKEND=Agg"
"%ICEBERG_PYTHON%" "%~dp0predict_iceberg.py" %*
exit /b %errorlevel%
