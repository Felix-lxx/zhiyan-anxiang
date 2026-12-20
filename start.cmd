@echo off
setlocal
cd /d "%~dp0"
if exist "backend\.venv\Scripts\python.exe" (
  "backend\.venv\Scripts\python.exe" -X utf8 scripts\start.py %*
) else (
  python -X utf8 scripts\start.py %*
)
set "status=%ERRORLEVEL%"
if not "%status%"=="0" if "%~1"=="" pause
exit /b %status%
