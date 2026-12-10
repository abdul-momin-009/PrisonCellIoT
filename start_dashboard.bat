
@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Project Python environment was not found.
  echo Open this folder in VS Code and check that .venv exists.
  pause
  exit /b 1
)

start "Prison Cell Backend" /D "%~dp0" "%~dp0.venv\Scripts\python.exe" "%~dp0server.py"
timeout /t 2 /nobreak >nul
start "Prison Cell Dashboard" /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0dashboard.py"

endlocal
