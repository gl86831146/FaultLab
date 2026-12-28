@echo off
cd /d "%~dp0"
python -B "adaptive_lab\benchmark_local.py"
pause
