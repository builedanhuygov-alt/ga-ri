@echo off
REM ==================================================================
REM GARI AgriTech AI Lab - Safe Manual Shutdown
REM Stops Session Watchdog, Cloudflare Tunnel & FastAPI Backend
REM Frees 100% of RAM & CPU; Preserves Models, Database & Logs
REM ==================================================================
setlocal
cd /d "%~dp0"

title GARI AI Lab - Manual Shutdown

where pwsh.exe >nul 2>nul
if %errorlevel% equ 0 (
    set "PS_BIN=pwsh.exe"
) else (
    set "PS_BIN=powershell.exe"
)

%PS_BIN% -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_gari_on_demand.ps1" %*
set "EXIT_CODE=%errorlevel%"

echo.
echo Press any key to close this console...
pause >nul
exit /b %EXIT_CODE%
