@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || (
    echo Cannot open the project directory.
    pause
    exit /b 1
)
if "%~1"=="" (
    title Zhiyan Anxiang - Local Server
    echo Starting Zhiyan Anxiang... Please keep this window open.
)
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "PYTHONNOUSERSITE=1"
if exist "%ProgramFiles%\nodejs\node.exe" set "PATH=%ProgramFiles%\nodejs;%PATH%"
set "ZHIYAN_PY=backend\.venv\Scripts\python.exe"
if not exist "%ZHIYAN_PY%" goto system_python
"%ZHIYAN_PY%" -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto system_python
"%ZHIYAN_PY%" -X utf8 -u "scripts\start.py" %*
goto finished

:system_python
py -3 -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto path_python
py -3 -X utf8 -u "scripts\start.py" %*
goto finished

:path_python
python -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto missing_python
python -X utf8 -u "scripts\start.py" %*
goto finished

:missing_python
echo Python 3.11 or newer is required. Check the Python installation and PATH.
set "status=1"
goto done

:finished
set "status=%ERRORLEVEL%"
:done
popd
if not "%status%"=="0" if "%~1"=="" pause
exit /b %status%
