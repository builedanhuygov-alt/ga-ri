@echo off
REM ==================================================================
REM GARI AgriTech AI Lab - On-Demand Manual Startup
REM Launches FastAPI AI Worker, Cloudflare Tunnel & Session Watchdog
REM ==================================================================
setlocal
cd /d "%~dp0"

title GARI AI Lab - On-Demand AI Worker Startup

where pwsh.exe >nul 2>nul
if %errorlevel% equ 0 (
    set "PS_BIN=pwsh.exe"
) else (
    set "PS_BIN=powershell.exe"
)

%PS_BIN% -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_gari_on_demand.ps1" %*
set "EXIT_CODE=%errorlevel%"

echo.
echo Press any key to close this console (GARI services remain running in background)...
pause >nul
exit /b %EXIT_CODE%
