@echo off
cd /d "%~dp0"
python -B deploy_lab\manage.py network-start
pause
