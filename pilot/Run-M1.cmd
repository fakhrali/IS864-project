@echo off
setlocal
cd /d "%~dp0"
echo IS-864   Milestone 1   Local pilot
echo Installs Python packages in .venv and pulls missing Ollama models ^(~8.8 GB total^).
echo Only the four hand-written controls will be executed. Model code stays as text.
choice /C YN /M "Start setup and pilot"
if errorlevel 2 exit /b 1
where py >nul 2>nul
if errorlevel 1 (
  python start.py --setup
) else (
  py -3.12 start.py --setup
)
if errorlevel 1 (
  echo Keep this window open and share the last error.
) else (
  echo Open M1-status.json for the shareable summary.
)
pause
