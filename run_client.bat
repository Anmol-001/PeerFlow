@echo off
setlocal
cd /d "%~dp0src\client"
echo Starting PeerFlow Client GUI...
"%~dp0.venv\Scripts\python.exe" app.py
pause
