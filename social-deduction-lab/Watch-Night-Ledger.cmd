@echo off
cd /d "%~dp0"
python -B "%~dp0village_view.py" %*
if errorlevel 1 pause
