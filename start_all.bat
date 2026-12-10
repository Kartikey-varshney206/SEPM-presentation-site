@echo off
title Transport AI Agents Hub - Launcher
cd /d "%~dp0"
echo Launching Backend and Frontend...
start "Transport AI Hub - Backend" cmd /k "%~dp0start_backend.bat"
timeout /t 3 /nobreak >nul
start "Transport AI Hub - Frontend" cmd /k "%~dp0start_frontend.bat"
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:5173
