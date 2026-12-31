@echo off
rem For Windows. Double-click to get the latest version of the app.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Open Finance Tracker once first, then run this again.
  pause
  exit /b 1
)
rem Kept on one line because the update may replace this file while it is running.
.venv\Scripts\python.exe update.py & echo. & pause & exit /b
