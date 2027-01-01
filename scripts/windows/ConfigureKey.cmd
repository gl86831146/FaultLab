@echo off
cd /d "%~dp0..\.." || exit /b 1
python configure.py
pause

