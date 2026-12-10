@echo off
cd /d "C:\Users\Lavit\Desktop\karnataka-transit-agent"

powershell -NoProfile -Command "try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1; exit 0 } catch { exit 1 }"
if %errorlevel% neq 0 (
    start "Karnataka Transit Server" /min cmd /c "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    powershell -NoProfile -Command "for ($i=0; $i -lt 15; $i++) { Start-Sleep -Milliseconds 700; try { $null = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 1; break } catch {} }"
)

start "" "http://127.0.0.1:8000/"
