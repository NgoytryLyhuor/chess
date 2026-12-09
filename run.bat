@echo off
rem Offline Chess launcher
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10+ and try again.
  pause
  exit /b 1
)

python -m app.main
if errorlevel 1 (
  echo.
  echo The app closed with an error. The message above explains why.
  pause
)
