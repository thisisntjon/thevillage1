@echo off
setlocal
pushd "%~dp0"
python -B personality_lab.py --story %*
set "story_exit=%errorlevel%"
if not "%story_exit%"=="0" pause
popd
exit /b %story_exit%
