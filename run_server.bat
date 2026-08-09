@echo off
cd /d "%~dp0"
echo Starting PeerFlow Server...
cd src
..\.venv\Scripts\python.exe -m server.server
pause
