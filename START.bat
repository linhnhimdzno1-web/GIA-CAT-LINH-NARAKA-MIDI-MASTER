@echo off
cd /d "%~dp0"
py -3 -m pip install -r requirements.txt
if errorlevel 1 (
  echo Could not install required packages. Check Python and Internet connection.
  pause
  exit /b 1
)
py -3 app_favorite.py
if errorlevel 1 pause
