@echo off
setlocal
pushd "%~dp0"
python -B village_view.py --replay results/village-replay.json
set "village_exit=%errorlevel%"
if not "%village_exit%"=="0" pause
popd
exit /b %village_exit%
