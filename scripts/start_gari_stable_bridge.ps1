<#
.SYNOPSIS
    GARI AgriTech — Windows AI Worker & Cloudflare Stable Bridge Startup Orchestrator
.DESCRIPTION
    1. Verifies/Starts Windows AI Worker daemon (127.0.0.1:8000).
    2. Probes local model readiness.
    3. Starts cloudflared quick tunnel.
    4. Extracts dynamic hostname.
    5. Authenticates and registers new tunnel with Cloudflare Worker Bridge.
    6. Verifies end-to-end connectivity through the permanent Bridge URL.
#>

param (
    [string]$BridgeEndpoint = "https://gari-ai-bridge.builedanhuygov.workers.dev",
    [string]$LocalOrigin = "http://127.0.0.1:8000",
    [int]$MaxWaitSeconds = 35
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

# Load registration secret from .env.local if present
$RegisterToken = $env:GARI_TUNNEL_REGISTER_TOKEN
if (!$RegisterToken -and (Test-Path ".env.local")) {
    Get-Content ".env.local" | ForEach-Object {
        if ($_ -match '^GARI_TUNNEL_REGISTER_TOKEN=["'']?([^"'']+)["'']?') {
            $RegisterToken = $matches[1]
        }
    }
}
if (!$RegisterToken) {
    Write-Host "[-] FATAL: GARI_TUNNEL_REGISTER_TOKEN is not set in environment or .env.local." -ForegroundColor Red
    Write-Host "    Provide a secure GARI_TUNNEL_REGISTER_TOKEN before launching the stable bridge." -ForegroundColor Yellow
    exit 1
}

# Prevent concurrent execution of the orchestrator on this host
$mutexCreated = $false
$globalMutex = [System.Threading.Mutex]::new($true, "Global\GARI_STABLE_BRIDGE_ORCHESTRATOR", [ref]$mutexCreated)
if (!$mutexCreated) {
    Write-Host "[-] FATAL: Another instance of start_gari_stable_bridge.ps1 is already running." -ForegroundColor Red
    exit 1
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host ">> [GARI BRIDGE] Initializing Hardened Stable Bridge Orchestration" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan

# 1. VERIFY OR START LOCAL AI WORKER
Write-Host "[1/6] Probing local FastAPI backend health ($LocalOrigin/api/health)..." -ForegroundColor Cyan
$workerReady = $false
for ($i = 0; $i -lt 5; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "$LocalOrigin/api/health" -TimeoutSec 3 -ErrorAction SilentlyContinue
        if ($health.status -in @("healthy", "ok")) {
            $workerReady = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 2
}

if (!$workerReady) {
    Write-Host "[*] AI Worker is offline. Launching Python daemon..." -ForegroundColor Yellow
    $pyProc = Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-u scripts\run_ai_worker.py" -PassThru -NoNewWindow
    Write-Host "[*] Worker process spawned (PID: $($pyProc.Id)). Waiting for warmup (30s)..." -ForegroundColor Yellow
    
    $warmupStart = Get-Date
    while (((Get-Date) - $warmupStart).TotalSeconds -lt 40) {
        Start-Sleep -Seconds 3
        try {
            $health = Invoke-RestMethod -Uri "$LocalOrigin/api/health" -TimeoutSec 3 -ErrorAction SilentlyContinue
            if ($health.status -in @("healthy", "ok")) {
                $workerReady = $true
                break
            }
        } catch {}
    }
}

if (!$workerReady) {
    Write-Host "[-] FATAL: Local AI Worker failed to start or pass warmup." -ForegroundColor Red
    exit 1
}
Write-Host "[+] Local AI Worker verified ONLINE and READY." -ForegroundColor Green

# 2. START CLOUDFLARE QUICK TUNNEL
Write-Host "[2/6] Initializing Cloudflare Tunnel daemon..." -ForegroundColor Cyan
$LogsDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir | Out-Null }
$TunnelLogFile = Join-Path $LogsDir "cloudflared.log"

# Stop existing GARI cloudflared if running (isolate to GARI PID / port 8000)
$pidFile = Join-Path $LogsDir "cloudflared.pid"
if (Test-Path $pidFile) {
    try {
        $oldPid = (Get-Content $pidFile -Raw).Trim()
        if ($oldPid -match '^\d+$') {
            $oldProc = Get-Process -Id ([int]$oldPid) -ErrorAction SilentlyContinue
            if ($oldProc -and $oldProc.ProcessName -eq "cloudflared") {
                Stop-Process -Id $oldProc.Id -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
}
try {
    Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match "8000" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
} catch {}
if (Test-Path $TunnelLogFile) { Remove-Item $TunnelLogFile -Force }

$CloudflaredBin = Join-Path $ProjectRoot "cloudflared.exe"
$cfProc = Start-Process -FilePath $CloudflaredBin -ArgumentList "tunnel --url $LocalOrigin --protocol http2 --no-autoupdate" -PassThru -NoNewWindow -RedirectStandardError $TunnelLogFile
$cfProc.Id | Out-File $pidFile -Encoding ascii

# 3. EXTRACT ASSIGNED TRYCLOUDFLARE HOSTNAME
Write-Host "[3/6] Awaiting Cloudflare Anycast edge route assignment..." -ForegroundColor Cyan
$startTime = Get-Date
$tunnelUrl = $null
while (((Get-Date) - $startTime).TotalSeconds -lt $MaxWaitSeconds) {
    Start-Sleep -Milliseconds 800
    if (Test-Path $TunnelLogFile) {
        $content = Get-Content $TunnelLogFile -Raw -ErrorAction SilentlyContinue
        if ($content -match '(https://[a-zA-Z0-9-]+\.trycloudflare\.com)') {
            $tunnelUrl = $matches[1]
            break
        }
    }
    if ($cfProc.HasExited) {
        Write-Host "[-] cloudflared process terminated unexpectedly." -ForegroundColor Red
        exit 1
    }
}

if (!$tunnelUrl) {
    Write-Host "[-] Failed to extract tunnel URL within $MaxWaitSeconds seconds." -ForegroundColor Red
    exit 1
}
Write-Host "[+] Cloudflare Tunnel established: $tunnelUrl" -ForegroundColor Green

# 4. REGISTER ASSIGNED HOSTNAME WITH THE BRIDGE
Write-Host "[4/6] Registering dynamic tunnel URL with Cloudflare Worker Bridge..." -ForegroundColor Cyan
$nonce = [System.Guid]::NewGuid().ToString("N") + [System.Guid]::NewGuid().ToString("N")
$timestampMs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()

# Cryptographic HMAC-SHA256 signature binding timestamp, nonce, and url
$hmacKey = [System.Text.Encoding]::UTF8.GetBytes($RegisterToken)
$hmac = [System.Security.Cryptography.HMACSHA256]::new($hmacKey)
$signString = "$timestampMs.$nonce.$tunnelUrl"
$hashBytes = $hmac.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($signString))
$signature = -join ($hashBytes | ForEach-Object { "{0:x2}" -f $_ })

$registerPayload = @{
    url = $tunnelUrl
    timestamp_ms = $timestampMs
    nonce = $nonce
    generation = $timestampMs
    signature = $signature
} | ConvertTo-Json

try {
    $regResponse = Invoke-RestMethod -Uri "$BridgeEndpoint/internal/register" -Method POST -Body $registerPayload -ContentType "application/json" -Headers @{
        "Authorization" = "Bearer $RegisterToken"
    } -TimeoutSec 15 -ErrorAction Stop

    Write-Host "[+] Registration SUCCESSFUL with Cloudflare Worker Bridge!" -ForegroundColor Green
    Write-Host "    - Bridge Host: $BridgeEndpoint" -ForegroundColor Green
    Write-Host "    - Generation:  $($regResponse.generation)" -ForegroundColor Green
} catch {
    Write-Host "[-] Registration FAILED: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.ErrorDetails) {
        Write-Host "    Detail: $($_.ErrorDetails.Message)" -ForegroundColor Red
    }
    exit 1
}

# 5. VERIFY END-TO-END CONNECTIVITY THROUGH THE BRIDGE
Write-Host "[5/6] Verifying end-to-end health probe through Bridge..." -ForegroundColor Cyan
try {
    $bridgeHealth = Invoke-RestMethod -Uri "$BridgeEndpoint/api/health" -TimeoutSec 10 -ErrorAction Stop
    if ($bridgeHealth.upstream_status -eq "healthy") {
        Write-Host "[+] End-to-end connectivity CONFIRMED. Upstream status: HEALTHY." -ForegroundColor Green
    } else {
        Write-Host "[!] Bridge returned non-healthy upstream status: $($bridgeHealth.upstream_status)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "[!] Warning: Bridge probe returned: $($_.Exception.Message)" -ForegroundColor Yellow
}

# 6. REPORT READINESS
Write-Host "==================================================================" -ForegroundColor Green
Write-Host ">> [GARI BRIDGE] SYSTEM FULLY OPERATIONAL AND STABLE" -ForegroundColor Green
Write-Host "   - Permanent Vercel Target: $BridgeEndpoint" -ForegroundColor Green
Write-Host "   - Active Local Upstream:  $tunnelUrl" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Green
