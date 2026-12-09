@echo off
cd /d "D:\Antigravity\AI Agent"
title YouTube AI Downloader Server
echo Starting YouTube AI Downloader Server (http://127.0.0.1:8765)...
".venv\Scripts\python.exe" server.py
pause
