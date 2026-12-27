@echo off
setlocal
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install from https://www.python.org/downloads/ and check "Add Python to PATH".
  pause
  exit /b 1
)
python "%~dp0winvitals.py" %*
echo.
pause
