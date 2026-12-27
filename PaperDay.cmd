@echo off
setlocal
title PaperDay Lite
pushd "%~dp0" || exit /b 1
py -3 -X utf8 -IB -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto launcher
python -X utf8 -IB -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto python
echo PaperDay needs Python 3.11 or newer.
echo https://www.python.org/downloads/windows/
echo Install Python, then open PaperDay.cmd again.
popd
pause
exit /b 1
:launcher
py -3 -X utf8 -IB windows\server.py %*
goto finish
:python
python -X utf8 -IB windows\server.py %*
:finish
set "result=%errorlevel%"
popd
if not "%result%"=="0" pause
exit /b %result%
