@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo IS864 - keep Docker Desktop and Ollama running. Launch only one copy.
where py >nul 2>nul
if errorlevel 1 (
  python start.py
) else (
  py -3.12 start.py
)
if errorlevel 1 (
  echo STOPPED. Keep this folder intact. Share the error shown above.
) else (
  echo Finished. Send IS864-Extension-Results.zip back for verification.
)
pause
