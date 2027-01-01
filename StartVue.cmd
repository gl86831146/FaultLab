@echo off
cd /d "%~dp0"
python start_local.py --vue
if errorlevel 1 pause
