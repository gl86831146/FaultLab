@echo off
chcp 65001 >nul
cd /d "%~dp0..\.." || exit /b 1
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=2"
set "OMP_NUM_THREADS=2"
echo FaultLab V2.0 - Local Semantic Retrieval Setup
echo Downloads about 1 GB of pinned ONNX models and optional CPU dependencies.
echo Files stay under this project's private\semantic_assets.
echo No DeepSeek requests, no upload of your documents, no change to the original Conda packages.
set /p "OK=Continue? Type Y and press Enter: "
if /i not "%OK%"=="Y" goto done
python -m semantic_lab.setup
if errorlevel 1 goto failed
echo Setup completed. Restart FaultLab and run the semantic retrieval evaluation.
goto done
:failed
echo Setup has not completed. Existing search modes remain usable. Share only the error text.
:done
pause
