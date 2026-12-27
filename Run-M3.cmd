@echo off
setlocal
cd /d "%~dp0"
echo IS864 M3 - keep Docker Desktop and Ollama open
where py >nul 2>nul
if errorlevel 1 (
  python start.py M3
) else (
  py -3.12 start.py M3
)
if errorlevel 1 (
  echo STOPPED. Capture the error above. Keep existing files for a restart.
) else (
  echo M3 complete. Results saved in IS864-results.zip.
)
pause
