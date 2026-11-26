@echo off
title Elevate Activity B2 - SERVER  (keep OPEN)
echo Starting the B2 backend (screenshots + AI)...
echo Keep this window open. Close it to stop.
echo.
cd /d "%~dp0"
py server_b2.py
if errorlevel 1 python server_b2.py
echo.
echo Backend stopped. If there was an error above, tell Claude.
pause >nul
