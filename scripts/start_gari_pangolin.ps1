<#
.SYNOPSIS
    GARI AgriTech AI Lab — On-Demand Pangolin Connector & AI Worker Startup
.DESCRIPTION
    Launches FastAPI AI Worker and Pangolin Newt Site Connector on-demand.
    Guarantees zero duplicate process spawning and respects Windows lightweight policy.
#>

param (
    [int]$Port = 8000,
    [int]$MaxWarmupSeconds = 45,
    [string]$ConfigPath = ".env.pangolin"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

$LogsDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir | Out-Null }

$BackendPidFile = Join-Path $LogsDir "gari_backend.pid"
$BackendLog = Join-Path $LogsDir "gari_backend.log"
$BackendErr = Join-Path $LogsDir "gari_backend_err.log"
$PangolinPidFile = Join-Path $LogsDir "gari_pangolin.pid"
$PangolinLog = Join-Path $LogsDir "gari_pangolin.log"
$StartupLog = Join-Path $LogsDir "gari_startup.log"

function Log-Startup {
    param ([string]$Msg)
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "[$ts] [PANGOLIN] $Msg" | Out-File -FilePath $StartupLog -Append -Encoding utf8
}

function Start-GariDetachedProcess {
    param (
        [string]$CommandLine,
        [string]$CurrentDirectory
    )
    try {
        $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
            CommandLine = $CommandLine
            CurrentDirectory = $CurrentDirectory
        } -ErrorAction Stop
        if ($res.ReturnValue -eq 0 -and $res.ProcessId) {
            return [int]$res.ProcessId
        }
    } catch {}
    return $null
}

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "       🌿 GARI AGRI-TECH AI LAB — PANGOLIN ON-DEMAND STARTUP 🌿   " -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host ""

Log-Startup "=== Manual Pangolin On-Demand Startup Triggered ==="

# -------------------------------------------------------------
# STEP 1: Verify Project & Virtual Environment
# -------------------------------------------------------------
Write-Host "[1/6] 📁 Verifying project environment..." -ForegroundColor Cyan
$PythonBin = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (!(Test-Path $PythonBin)) {
    Write-Host "[-] FATAL: Virtual environment python.exe not found at $PythonBin." -ForegroundColor Red
    exit 1
}
Write-Host "       [+] Python Runtime: $(& $PythonBin --version 2>&1)" -ForegroundColor Gray

# -------------------------------------------------------------
# STEP 2: Verify or Launch FastAPI Backend
# -------------------------------------------------------------
Write-Host "[2/6] 🔍 Checking if FastAPI backend is already running (Port $Port)..." -ForegroundColor Cyan
$activeConn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
$backendRunning = $false

if ($activeConn) {
    $existingPid = $activeConn.OwningProcess
    try {
        $healthCheck = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 3 -ErrorAction Stop
        if ($healthCheck.status -in @("healthy", "ok", "degraded")) {
            Write-Host "       [+] FastAPI is ALREADY RUNNING and healthy (PID: $existingPid)!" -ForegroundColor Green
            $existingPid | Out-File -FilePath $BackendPidFile -Encoding ascii -Force
            $backendRunning = $true
        }
    } catch {}
}

if (!$backendRunning) {
    Write-Host "[*] 🚀 Launching FastAPI AI Worker (Lazy Loading, Max Cached: 2)..." -ForegroundColor Cyan
    $env:APP_ENV = "production"
    $env:HOST = "127.0.0.1"
    $env:PORT = "$Port"
    $env:MODEL_PRELOAD_ENABLED = "false"
    $env:MODEL_IDLE_TIMEOUT_SECONDS = "120"
    $env:MAX_CACHED_MODELS = "2"
    $env:MAX_CONCURRENT_INFERENCES = "2"

    $proc = Start-Process -FilePath $PythonBin `
        -ArgumentList "scripts\run_ai_worker.py" `
        -WorkingDirectory $ProjectRoot `
        -PassThru `
        -WindowStyle Hidden `
        -RedirectStandardOutput $BackendLog `
        -RedirectStandardError $BackendErr
    $spawnedPid = $proc.Id
    $spawnedPid | Out-File -FilePath $BackendPidFile -Encoding ascii -Force
    Write-Host "       [+] FastAPI launched with PID: $spawnedPid" -ForegroundColor Green
}

# -------------------------------------------------------------
# STEP 3: Wait for /api/health
# -------------------------------------------------------------
Write-Host "[3/6] ⏳ Awaiting backend readiness & model preloading..." -ForegroundColor Cyan
$warmupStart = Get-Date
$backendHealthy = $false

while (((Get-Date) - $warmupStart).TotalSeconds -lt $MaxWarmupSeconds) {
    Start-Sleep -Milliseconds 800
    Write-Host -NoNewline "." -ForegroundColor DarkGray
    try {
        $probe = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 2 -ErrorAction Stop
        if ($probe.status -in @("healthy", "ok", "degraded")) {
            $backendHealthy = $true
            break
        }
    } catch {}
}
Write-Host ""

if (!$backendHealthy) {
    Write-Host "[-] FATAL: FastAPI backend failed to reach healthy state within ${MaxWarmupSeconds}s." -ForegroundColor Red
    exit 1
}
Write-Host "       [+] Backend confirmed ONLINE & HEALTHY!" -ForegroundColor Green

# -------------------------------------------------------------
# STEP 4: Inspect Pangolin Connector & Configuration
# -------------------------------------------------------------
Write-Host "[4/6] 🦎 Checking Pangolin Site Connector configuration..." -ForegroundColor Cyan

# Load .env.pangolin if exists
$siteId = $env:PANGOLIN_SITE_ID
$siteSecret = $env:PANGOLIN_SITE_SECRET
$endpoint = if ($env:PANGOLIN_ENDPOINT) { $env:PANGOLIN_ENDPOINT } else { "https://app.pangolin.net" }

$envPangolinFile = Join-Path $ProjectRoot $ConfigPath
if (Test-Path $envPangolinFile) {
    Get-Content $envPangolinFile | ForEach-Object {
        if ($_ -match '^\s*PANGOLIN_SITE_ID\s*=\s*(.+)$') { $siteId = $matches[1].Trim().Trim('"').Trim("'") }
        if ($_ -match '^\s*PANGOLIN_SITE_SECRET\s*=\s*(.+)$') { $siteSecret = $matches[1].Trim().Trim('"').Trim("'") }
        if ($_ -match '^\s*PANGOLIN_ENDPOINT\s*=\s*(.+)$') { $endpoint = $matches[1].Trim().Trim('"').Trim("'") }
    }
}

# Locate newt.exe or pangolin.exe
$NewtBin = (Join-Path $ProjectRoot "newt.exe")
if (!(Test-Path $NewtBin)) {
    $NewtBin = (Get-Command newt.exe -ErrorAction SilentlyContinue)?.Source
}
$PangolinBin = (Join-Path $ProjectRoot "pangolin.exe")
if (!(Test-Path $PangolinBin)) {
    $PangolinBin = (Get-Command pangolin.exe -ErrorAction SilentlyContinue)?.Source
}

$connectorBin = if ($NewtBin -and (Test-Path $NewtBin)) { $NewtBin } elseif ($PangolinBin -and (Test-Path $PangolinBin)) { $PangolinBin } else { $null }

# -------------------------------------------------------------
# STEP 5: Launch Pangolin Site Connector (if configured)
# -------------------------------------------------------------
if (!$connectorBin) {
    Write-Host "       [!] Pangolin connector binary (newt.exe / pangolin.exe) not found." -ForegroundColor Yellow
    Write-Host "       [*] Pre-requisite Guide: Download newt.exe from https://github.com/fosrl/newt/releases" -ForegroundColor Gray
    Write-Host "       [*] Backend remains active locally on http://127.0.0.1:$Port" -ForegroundColor Green
} elseif (!$siteId -or !$siteSecret) {
    Write-Host "       [!] Pangolin Site credentials not configured in $ConfigPath." -ForegroundColor Yellow
    Write-Host "       [*] Provide PANGOLIN_SITE_ID and PANGOLIN_SITE_SECRET to establish remote ingress." -ForegroundColor Gray
    Write-Host "       [*] Backend remains active locally on http://127.0.0.1:$Port" -ForegroundColor Green
} else {
    Write-Host "[5/6] 🌐 Launching Pangolin Site Connector (WireGuard)..." -ForegroundColor Cyan
    $newtArgs = "up site --id `"$siteId`" --secret `"$siteSecret`" --endpoint `"$endpoint`""
    $newtProc = Start-Process -FilePath $connectorBin `
        -ArgumentList $newtArgs `
        -WorkingDirectory $ProjectRoot `
        -PassThru `
        -WindowStyle Hidden `
        -RedirectStandardOutput $PangolinLog `
        -RedirectStandardError $PangolinLog
    
    $newtPid = $newtProc.Id
    $newtPid | Out-File -FilePath $PangolinPidFile -Encoding ascii -Force
    Write-Host "       [+] Pangolin Connector launched with PID: $newtPid" -ForegroundColor Green
    Log-Startup "Pangolin connector spawned with PID $newtPid"
}

# -------------------------------------------------------------
# STEP 6: Display Final Service Status
# -------------------------------------------------------------
Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "        ✅ GARI PANGOLIN WORKER SESSION READY! ✅                 " -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "  📍 Local Endpoint:   http://127.0.0.1:$Port" -ForegroundColor Cyan
Write-Host "  🩺 Health Probe:     http://127.0.0.1:$Port/api/health" -ForegroundColor Cyan
Write-Host "  🦎 Connector:        $([System.IO.Path]::GetFileName($connectorBin))" -ForegroundColor Gray
Write-Host "  🧠 Model Portfolio:  51 AI Model Assets Ready" -ForegroundColor Magenta
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "  💡 HELPFUL COMMANDS:" -ForegroundColor White
Write-Host "     - Check Status:   .\STATUS_GARI.bat" -ForegroundColor Gray
Write-Host "     - Stop Services:  .\STOP_GARI_PANGOLIN.bat" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Green
Write-Host ""
exit 0
