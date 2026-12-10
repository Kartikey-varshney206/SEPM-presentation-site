@echo off
title Transport AI Agents Hub - Frontend (Port 5173)
cd /d "%~dp0frontend"
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)
echo Starting Transport AI Agents Hub Frontend on http://127.0.0.1:5173 ...
call npm run dev
pause
