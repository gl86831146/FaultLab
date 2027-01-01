@echo off
cd /d "%~dp0..\.." || exit /b 1
python -B "restart_local.py"
pause
