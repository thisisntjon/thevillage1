@echo off
setlocal
pushd "%~dp0"
python -B personality_lab.py %*
set "village_exit=%errorlevel%"
if not "%village_exit%"=="0" pause
popd
exit /b %village_exit%
