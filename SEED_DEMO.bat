@echo off
title Elevate Activity - load demo data
echo Loading sample data (5 recruiters, today + yesterday)...
echo This is only for showing the portal full in a demo.
echo.
cd /d "%~dp0"
py seed_demo.py
if errorlevel 1 python seed_demo.py
echo.
echo Done. Open http://localhost:8001 and refresh.
pause
