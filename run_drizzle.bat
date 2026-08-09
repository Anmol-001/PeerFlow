@echo off
setlocal
cd /d "%~dp0"
echo Starting PeerFlow Server and Client on Localhost...

:: Start Server in a separate window
start "PeerFlow Server" cmd /k "cd /d \"%~dp0src\" && \"%~dp0.venv\Scripts\python.exe\" -m server.server"

:: Wait 2 seconds
ping 127.0.0.1 -n 3 >nul

:: Launch Client GUI
cd /d "%~dp0src\client"
"%~dp0.venv\Scripts\python.exe" app.py
pause
