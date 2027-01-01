@echo off
cd /d "%~dp0..\.." || exit /b 1
python -B "adaptive_lab\benchmark_local.py"
pause
