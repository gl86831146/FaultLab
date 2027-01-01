@echo off
cd /d "%~dp0..\.." || exit /b 1
python -B deploy_lab\manage.py network-start
pause
