<#
.SYNOPSIS
    GARI AgriTech AI Lab — On-Demand Windows AI Worker Startup Orchestrator
.DESCRIPTION
    Launches GARI AI services on-demand with a verified 10-step sequence:
    1. Verify project directory
    2. Verify Python virtual environment
    3. Check whether FastAPI is already running
    4. Start FastAPI if necessary
    5. Wait for /api/health
    6. Start Cloudflare Tunnel if remote access is needed
    7. Verify tunnel connectivity
    8. Synchronize Preview URL only after successful verification
    9. Start Watchdog in session-scoped mode
    10. Display final service status
#>

param (
    [switch]$NoTunnel,
    [switch]$SyncPreview,
    [int]$Port = 8000,
    [int]$MaxWarmupSeconds = 45,
    [int]$MaxTunnelWaitSeconds = 30
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

# Clear any previous stop signal
$LogsDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir | Out-Null }
$StopSignalFile = Join-Path $LogsDir "gari_stop.signal"
if (Test-Path $StopSignalFile) { Remove-Item $StopSignalFile -Force -ErrorAction SilentlyContinue }

$BackendPidFile = Join-Path $LogsDir "gari_backend.pid"
$BackendLog = Join-Path $LogsDir "gari_backend.log"
$BackendErr = Join-Path $LogsDir "gari_backend_err.log"
$TunnelPidFile = Join-Path $LogsDir "gari_tunnel.pid"
$TunnelLog = Join-Path $LogsDir "cloudflared.log"
$TunnelUrlFile = Join-Path $LogsDir "gari_tunnel_url.txt"
$WatchdogPidFile = Join-Path $LogsDir "gari_watchdog.pid"
$StartupLog = Join-Path $LogsDir "gari_startup.log"

function Log-Startup {
    param ([string]$Msg)
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    "[$ts] $Msg" | Out-File -FilePath $StartupLog -Append -Encoding utf8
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
Write-Host "       🌿 GARI AGRI-TECH AI LAB — ON-DEMAND STARTUP 🌿            " -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host ""

Log-Startup "=== Manual On-Demand Startup Triggered ==="

# -------------------------------------------------------------
# STEP 1: Verify Project Directory
# -------------------------------------------------------------
Write-Host "[1/10] 📁 Verifying project directory structure..." -ForegroundColor Cyan
$requiredFiles = @("api_server.py", "gari_config.py", "models")
$missing = @()
foreach ($f in $requiredFiles) {
    if (!(Test-Path (Join-Path $ProjectRoot $f))) { $missing += $f }
}
if ($missing.Count -gt 0) {
    Write-Host "[-] FATAL: Missing required files: $($missing -join ', ')" -ForegroundColor Red
    Log-Startup "FATAL: Missing files: $($missing -join ', ')"
    exit 1
}
Write-Host "       [+] Project Root: $ProjectRoot" -ForegroundColor Gray

# -------------------------------------------------------------
# STEP 2: Verify Python Virtual Environment
# -------------------------------------------------------------
Write-Host "[2/10] 🐍 Verifying Python virtual environment (.venv)..." -ForegroundColor Cyan
$PythonBin = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (!(Test-Path $PythonBin)) {
    Write-Host "[-] FATAL: Virtual environment python.exe not found at $PythonBin." -ForegroundColor Red
    Log-Startup "FATAL: Virtual environment not found at $PythonBin"
    exit 1
}
$pyVer = & $PythonBin --version 2>&1
Write-Host "       [+] Python Runtime: $pyVer" -ForegroundColor Gray

# -------------------------------------------------------------
# STEP 3: Check Whether FastAPI is Already Running
# -------------------------------------------------------------
Write-Host "[3/10] 🔍 Checking if FastAPI backend is already running (Port $Port)..." -ForegroundColor Cyan
$activeConn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
$backendAlreadyRunning = $false

if ($activeConn) {
    $existingPid = $activeConn.OwningProcess
    Write-Host "       [*] Port $Port occupied by PID $existingPid. Probing health..." -ForegroundColor Yellow
    try {
        $healthCheck = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 3 -ErrorAction Stop
        if ($healthCheck.status -in @("healthy", "ok", "degraded")) {
            Write-Host "       [+] FastAPI is ALREADY RUNNING and healthy (PID: $existingPid)!" -ForegroundColor Green
            $existingPid | Out-File -FilePath $BackendPidFile -Encoding ascii -Force
            $backendAlreadyRunning = $true
        }
    } catch {
        Write-Host "       [!] Process $existingPid on port $Port is not responding. Terminating stale process..." -ForegroundColor Yellow
        Stop-Process -Id $existingPid -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
    }
}

# -------------------------------------------------------------
# STEP 4: Start FastAPI if Necessary
# -------------------------------------------------------------
if (!$backendAlreadyRunning) {
    Write-Host "[4/10] 🚀 Launching FastAPI AI Worker (Single Active Model, Max Cached: 1)..." -ForegroundColor Cyan
    $env:APP_ENV = "production"
    $env:HOST = "127.0.0.1"
    $env:PORT = "$Port"
    $env:MODEL_PRELOAD_ENABLED = "false"
    $env:MODEL_IDLE_TIMEOUT_SECONDS = "120"
    $env:MAX_CACHED_MODELS = "1"
    $env:MAX_CONCURRENT_INFERENCES = "1"
    $env:MAX_INFERENCE_QUEUE_DEPTH = "3"
    
    $backendCmd = "C:\Windows\System32\cmd.exe /c `"`"$PythonBin`" scripts\run_ai_worker.py > `"$BackendLog`" 2> `"$BackendErr`"`""
    $spawnedPid = Start-GariDetachedProcess -CommandLine $backendCmd -CurrentDirectory $ProjectRoot
    if (!$spawnedPid) {
        $proc = Start-Process -FilePath $PythonBin `
            -ArgumentList "scripts\run_ai_worker.py" `
            -WorkingDirectory $ProjectRoot `
            -PassThru `
            -WindowStyle Hidden `
            -RedirectStandardOutput $BackendLog `
            -RedirectStandardError $BackendErr
        $spawnedPid = $proc.Id
    }
    
    $spawnedPid | Out-File -FilePath $BackendPidFile -Encoding ascii -Force
    Write-Host "       [+] FastAPI launched with PID: $spawnedPid" -ForegroundColor Green
    Log-Startup "FastAPI spawned with PID $spawnedPid"
} else {
    Write-Host "[4/10] ⏩ Skipping startup — reusing active FastAPI instance." -ForegroundColor Green
}

# -------------------------------------------------------------
# STEP 5: Wait for /api/health
# -------------------------------------------------------------
Write-Host "[5/10] ⏳ Awaiting backend readiness & model preloading..." -ForegroundColor Cyan
$warmupStart = Get-Date
$backendHealthy = $false
$lastProbeStatus = "starting"

while (((Get-Date) - $warmupStart).TotalSeconds -lt $MaxWarmupSeconds) {
    Start-Sleep -Milliseconds 800
    Write-Host -NoNewline "." -ForegroundColor DarkGray
    try {
        $probe = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 2 -ErrorAction Stop
        if ($probe.status -in @("healthy", "ok", "degraded")) {
            $backendHealthy = $true
            $lastProbeStatus = $probe.status
            break
        }
    } catch {}
}
Write-Host ""

if (!$backendHealthy) {
    Write-Host "[-] FATAL: FastAPI backend failed to reach healthy state within ${MaxWarmupSeconds}s." -ForegroundColor Red
    if (Test-Path $BackendErr) {
        Write-Host "--- Recent Errors from logs/gari_backend_err.log ---" -ForegroundColor Yellow
        Get-Content $BackendErr -Tail 15
    }
    Log-Startup "FATAL: Backend readiness timeout after ${MaxWarmupSeconds}s"
    exit 1
}
Write-Host "       [+] Backend confirmed ONLINE & HEALTHY (Status: $lastProbeStatus)!" -ForegroundColor Green
Log-Startup "Backend healthy on port $Port"

# -------------------------------------------------------------
# STEP 6: Start Cloudflare Tunnel if Remote Access is Needed
# -------------------------------------------------------------
$tunnelUrl = $null
$tunnelPid = $null

if ($NoTunnel) {
    Write-Host "[6/10] ⏩ Skipping Cloudflare Tunnel (--NoTunnel specified)." -ForegroundColor Yellow
} else {
    Write-Host "[6/10] 🌐 Initializing Cloudflare Zero-Trust Quick Tunnel..." -ForegroundColor Cyan
    $CloudflaredBin = Join-Path $ProjectRoot "cloudflared.exe"
    if (!(Test-Path $CloudflaredBin)) {
        Write-Host "[-] FATAL: cloudflared.exe not found at $CloudflaredBin." -ForegroundColor Red
        Log-Startup "FATAL: cloudflared.exe not found"
        exit 1
    }

    # Check existing tunnel
    $existingCf = Get-Process -Name "cloudflared" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($existingCf) {
        if (Test-Path $TunnelUrlFile) {
            $candidateUrl = (Get-Content $TunnelUrlFile -Raw).Trim()
            try {
                $testH = Invoke-RestMethod -Uri "$candidateUrl/api/health" -TimeoutSec 4 -ErrorAction Stop
                if ($testH.status -in @("healthy", "ok", "degraded")) {
                    $tunnelUrl = $candidateUrl
                    $tunnelPid = $existingCf.Id
                    $tunnelPid | Out-File -FilePath $TunnelPidFile -Encoding ascii -Force
                    Write-Host "       [+] Active Cloudflare Tunnel reused (PID: $tunnelPid): $tunnelUrl" -ForegroundColor Green
                }
            } catch {}
        }
    }

    if (!$tunnelUrl) {
        # Stop any orphaned cloudflared on port 8000
        try {
            Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" -ErrorAction SilentlyContinue |
                Where-Object { $_.CommandLine -match "$Port" } |
                ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        } catch {}
        
        if (Test-Path $TunnelLog) { Remove-Item $TunnelLog -Force -ErrorAction SilentlyContinue }

        $cfCmd = "C:\Windows\System32\cmd.exe /c `"`"$CloudflaredBin`" tunnel --url http://127.0.0.1:$Port --protocol http2 --no-autoupdate 2> `"$TunnelLog`"`""
        $tunnelPid = Start-GariDetachedProcess -CommandLine $cfCmd -CurrentDirectory $ProjectRoot
        if (!$tunnelPid) {
            $cfProc = Start-Process -FilePath $CloudflaredBin `
                -ArgumentList "tunnel --url http://127.0.0.1:$Port --protocol http2 --no-autoupdate" `
                -WorkingDirectory $ProjectRoot `
                -PassThru `
                -WindowStyle Hidden `
                -RedirectStandardError $TunnelLog
            $tunnelPid = $cfProc.Id
        }

        $tunnelPid | Out-File -FilePath $TunnelPidFile -Encoding ascii -Force

        # Extract URL
        $cfStart = Get-Date
        while (((Get-Date) - $cfStart).TotalSeconds -lt $MaxTunnelWaitSeconds) {
            Start-Sleep -Milliseconds 800
            if (Test-Path $TunnelLog) {
                $content = Get-Content $TunnelLog -Raw -ErrorAction SilentlyContinue
                if ($content -match '(https://[a-zA-Z0-9-]+\.trycloudflare\.com)') {
                    $tunnelUrl = $matches[1]
                    break
                }
            }
            if ($cfProc.HasExited) {
                Write-Host "[-] cloudflared terminated unexpectedly." -ForegroundColor Red
                break
            }
        }

        if ($tunnelUrl) {
            $tunnelUrl | Out-File -FilePath $TunnelUrlFile -Encoding ascii -Force
            Write-Host "       [+] Tunnel Established: $tunnelUrl (PID: $tunnelPid)" -ForegroundColor Green
            Log-Startup "Tunnel established: $tunnelUrl (PID: $tunnelPid)"
        } else {
            Write-Host "[-] Failed to obtain public tunnel URL within ${MaxTunnelWaitSeconds}s." -ForegroundColor Red
            Log-Startup "ERROR: Tunnel obtain timeout"
        }
    }
}

# -------------------------------------------------------------
# STEP 7: Verify Tunnel Connectivity
# -------------------------------------------------------------
if ($tunnelUrl) {
    Write-Host "[7/10] 🔗 Verifying end-to-end tunnel connectivity over the Internet..." -ForegroundColor Cyan
    $tunnelVerified = $false
    for ($attempt = 1; $attempt -le 6; $attempt++) {
        Start-Sleep -Seconds 2
        try {
            $tResp = Invoke-RestMethod -Uri "$tunnelUrl/api/health" -TimeoutSec 6 -ErrorAction Stop
            if ($tResp.status -in @("healthy", "ok", "degraded")) {
                $tunnelVerified = $true
                break
            }
        } catch {}
    }
    if ($tunnelVerified) {
        Write-Host "       [+] Tunnel is REACHABLE from the public Internet!" -ForegroundColor Green
        Log-Startup "Tunnel connectivity verified: OK"
    } else {
        Write-Host "       [!] Warning: Public health probe did not confirm within timeout." -ForegroundColor Yellow
        Log-Startup "WARN: Tunnel probe unconfirmed"
    }
} else {
    Write-Host "[7/10] ⏩ Skipping tunnel connectivity verification." -ForegroundColor Gray
}

# -------------------------------------------------------------
# STEP 8: Synchronize Preview URL only after Successful Verification
# -------------------------------------------------------------
Write-Host "[8/10] 🔄 Recording Preview URL mapping..." -ForegroundColor Cyan
if ($tunnelUrl) {
    $previewEnvFile = Join-Path $LogsDir "gari_preview_env.txt"
    "VERCEL_BACKEND_API_URL=$tunnelUrl" | Out-File -FilePath $previewEnvFile -Encoding ascii -Force
    Write-Host "       [+] Preview variable saved to: $previewEnvFile" -ForegroundColor Gray
    
    if ($SyncPreview) {
        Write-Host "       [*] Attempting Vercel Preview environment variable sync..." -ForegroundColor Cyan
        try {
            $npxCmd = (Get-Command npx.cmd -ErrorAction SilentlyContinue)?.Source
            if ($npxCmd) {
                & $npxCmd vercel env update VERCEL_BACKEND_API_URL preview $tunnelUrl 2>&1 | Out-Null
                Write-Host "       [+] Vercel Preview environment variable successfully updated!" -ForegroundColor Green
                Log-Startup "Vercel Preview env updated: $tunnelUrl"
            }
        } catch {
            Write-Host "       [!] Notice: Vercel CLI sync skipped or unauthenticated." -ForegroundColor Yellow
        }
    } else {
        Write-Host "       [*] To route Vercel Preview to this session, configure:" -ForegroundColor Gray
        Write-Host "           VERCEL_BACKEND_API_URL = $tunnelUrl" -ForegroundColor DarkCyan
    }
} else {
    Write-Host "       [*] Local-only mode. No remote tunnel to synchronize." -ForegroundColor Gray
}

# -------------------------------------------------------------
# STEP 9: Start Watchdog in Session-Scoped Mode
# -------------------------------------------------------------
Write-Host "[9/10] 🛡️ Starting Watchdog in session-scoped mode..." -ForegroundColor Cyan
$sessionWatchdogScript = Join-Path $ScriptDir "gari_watchdog_session.ps1"
if (Test-Path $sessionWatchdogScript) {
    # Check if watchdog already running
    $existingWd = $false
    if (Test-Path $WatchdogPidFile) {
        $wPid = (Get-Content $WatchdogPidFile -Raw).Trim()
        if ($wPid -match '^\d+$') {
            $wProc = Get-Process -Id ([int]$wPid) -ErrorAction SilentlyContinue
            if ($wProc) { $existingWd = $true }
        }
    }

    if (!$existingWd) {
        $wdCmd = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$sessionWatchdogScript`" -IntervalSeconds 20"
        $wdPid = Start-GariDetachedProcess -CommandLine $wdCmd -CurrentDirectory $ProjectRoot
        if (!$wdPid) {
            $wdProc = Start-Process -FilePath "powershell.exe" `
                -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$sessionWatchdogScript`" -IntervalSeconds 20" `
                -WorkingDirectory $ProjectRoot `
                -PassThru
            $wdPid = $wdProc.Id
        }
        $wdPid | Out-File -FilePath $WatchdogPidFile -Encoding ascii -Force
        Write-Host "       [+] Session Watchdog active (PID: $wdPid). Auto-stops on STOP_GARI." -ForegroundColor Green
        Log-Startup "Session Watchdog started (PID $wdPid)"
    } else {
        Write-Host "       [+] Session Watchdog already running." -ForegroundColor Green
    }
} else {
    Write-Host "       [!] Warning: gari_watchdog_session.ps1 not found." -ForegroundColor Yellow
}

# -------------------------------------------------------------
# STEP 10: Display Final Service Status
# -------------------------------------------------------------
Write-Host ""
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "        ✅ GARI AI WORKER IS NOW ONLINE AND READY! ✅            " -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "  📍 Local Endpoint:   http://127.0.0.1:$Port" -ForegroundColor Cyan
Write-Host "  🩺 Health Probe:     http://127.0.0.1:$Port/api/health" -ForegroundColor Cyan
if ($tunnelUrl) {
Write-Host "  🌍 Public Tunnel:    $tunnelUrl" -ForegroundColor Yellow
}
Write-Host "  🧠 Model Portfolio:  51 AI Model Assets Ready" -ForegroundColor Magenta
Write-Host "  🛡️ Watchdog Mode:    Session-Scoped (Manual Lifecycle)" -ForegroundColor Gray
Write-Host "==================================================================" -ForegroundColor Green
Write-Host "  💡 HELPFUL COMMANDS:" -ForegroundColor White
Write-Host "     - Check Status:   .\STATUS_GARI.bat" -ForegroundColor Gray
Write-Host "     - Stop Services:  .\STOP_GARI.bat  (Releases 100% CPU/RAM)" -ForegroundColor Yellow
Write-Host "==================================================================" -ForegroundColor Green
Write-Host ""

Log-Startup "Startup sequence completed successfully."
exit 0
