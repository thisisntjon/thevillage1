@echo off
setlocal
pushd "%~dp0"
python -B study_objects.py --apply %*
set "calibration_exit=%errorlevel%"
if not "%calibration_exit%"=="0" pause
popd
exit /b %calibration_exit%
