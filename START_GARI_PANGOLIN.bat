@echo off
REM ==================================================================
REM GARI AgriTech AI Lab - On-Demand Pangolin Startup
REM Launches FastAPI AI Worker & Pangolin Newt Site Connector
REM ==================================================================
setlocal
cd /d "%~dp0"

title GARI AI Lab - Pangolin On-Demand Startup

where pwsh.exe >nul 2>nul
if %errorlevel% equ 0 (
    set "PS_BIN=pwsh.exe"
) else (
    set "PS_BIN=powershell.exe"
)

%PS_BIN% -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_gari_pangolin.ps1" %*
set "EXIT_CODE=%errorlevel%"

echo.
echo Press any key to close this console (Services remain running in background)...
pause >nul
exit /b %EXIT_CODE%
