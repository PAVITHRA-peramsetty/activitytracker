@echo off
title Elevate Activity B2 - CAPTURE agent  (keep OPEN)
echo Starting the capture agent (your own screen only)...
echo Keep this window open. Ctrl+C to stop.
echo.
cd /d "%~dp0"
py capture_agent.py
if errorlevel 1 python capture_agent.py
echo.
pause >nul
