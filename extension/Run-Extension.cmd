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
  echo Run stopped. Review the error above. Keep this folder intact to resume.
) else (
  echo Run complete. Results saved in IS864-Extension-Results.zip.
)
pause
