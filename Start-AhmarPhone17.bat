@echo off
REM AhmarPhone 17 - Visible starter, use this if the desktop icon does nothing.
REM It shows every error on screen instead of failing silently.
title AhmarPhone 17
echo Starting AhmarPhone 17...
echo If Python is missing, run auto_setup.ps1 first, it installs Python now.
where pythonw.exe
if errorlevel 1 (
  echo.
  echo ERROR: pythonw.exe was not found in PATH.
  echo Running auto_setup.ps1 to install Python...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0auto_setup.ps1"
  echo.
  echo Setup finished. Trying to start the app again...
)
pythonw "%~dp0app.py"
if errorlevel 1 (
  echo.
  echo ERROR: The app did not start. Error code: %errorlevel%
  echo Try: right-click this file and choose "Run as administrator"
  pause
)
