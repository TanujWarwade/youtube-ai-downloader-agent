@echo off
cd /d "D:\Antigravity\AI Agent"
title TubeBot AI Server
echo Starting TubeBot AI Server (http://127.0.0.1:8765)...
".venv\Scripts\python.exe" server.py
pause
