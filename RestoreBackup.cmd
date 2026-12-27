@echo off
cd /d "%~dp0"
python -m maintenance_lab.cli recover
pause
