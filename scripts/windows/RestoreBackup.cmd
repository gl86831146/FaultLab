@echo off
cd /d "%~dp0..\.." || exit /b 1
python -m maintenance_lab.cli recover
pause
