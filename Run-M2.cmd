@echo off
setlocal
cd /d "%~dp0"
echo IS864 M2 - keep Docker Desktop and Ollama open
where py >nul 2>nul
if errorlevel 1 (
  python start.py M2
) else (
  py -3.12 start.py M2
)
if errorlevel 1 (
  echo STOPPED. Capture the error above. Keep existing files for a restart.
) else (
  echo M2 finished. Continue with Run-M3.cmd.
)
pause
