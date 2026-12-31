@echo off
REM ==================================================================
REM GARI AgriTech AI Lab - On-Demand Status Inspector
REM Read-Only Diagnostic Check (Does NOT start or stop services)
REM ==================================================================
setlocal
cd /d "%~dp0"

title GARI AI Lab - Service Status Inspector

where pwsh.exe >nul 2>nul
if %errorlevel% equ 0 (
    set "PS_BIN=pwsh.exe"
) else (
    set "PS_BIN=powershell.exe"
)

%PS_BIN% -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\status_gari_on_demand.ps1" %*
set "EXIT_CODE=%errorlevel%"

echo.
echo Press any key to close this status window...
pause >nul
exit /b %EXIT_CODE%
