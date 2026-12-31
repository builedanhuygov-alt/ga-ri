<#
.SYNOPSIS
    GARI AgriTech AI Lab — Session-Scoped Watchdog (On-Demand Mode)
.DESCRIPTION
    Monitors FastAPI AI Worker and Cloudflare Tunnel during an active manual session.
    Terminates gracefully when STOP_GARI is executed or when gari_stop.signal is placed.
    Guarantees bounded retries (max 3 per 10 mins) and never runs at Windows startup.
#>

param (
    [int]$IntervalSeconds = 20,
    [int]$Port = 8000,
    [int]$MaxRestartsInWindow = 3,
    [int]$WindowMinutes = 10
)

$ErrorActionPreference = "SilentlyContinue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

$LogsDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogsDir)) { New-Item -ItemType Directory -Path $LogsDir | Out-Null }

$WatchdogPidFile = Join-Path $LogsDir "gari_watchdog.pid"
$StopSignalFile = Join-Path $LogsDir "gari_stop.signal"
$WatchdogLog = Join-Path $LogsDir "gari_watchdog.log"
$RestartStateFile = Join-Path $LogsDir "watchdog_restarts.json"

# Write PID
$PID | Out-File -FilePath $WatchdogPidFile -Encoding ascii -Force

function Write-SessionLog {
    param ([string]$Level, [string]$Message)
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $line = "[$ts] [$Level] [SESSION_WATCHDOG] $Message"
    $line | Out-File -FilePath $WatchdogLog -Append -Encoding utf8
}

function Cleanup-Watchdog {
    Write-SessionLog "INFO" "Session watchdog terminating gracefully."
    if (Test-Path $WatchdogPidFile) { Remove-Item $WatchdogPidFile -Force -ErrorAction SilentlyContinue }
    if (Test-Path $StopSignalFile) { Remove-Item $StopSignalFile -Force -ErrorAction SilentlyContinue }
}

function Get-RestartHistory {
    if (Test-Path $RestartStateFile) {
        try {
            $data = Get-Content $RestartStateFile -Raw | ConvertFrom-Json
            $cutoff = (Get-Date).AddMinutes(-$WindowMinutes)
            $validTimes = @()
            foreach ($t in $data.restart_timestamps) {
                $dt = [DateTime]::Parse($t)
                if ($dt -gt $cutoff) { $validTimes += $t }
            }
            return $validTimes
        } catch {
            return @()
        }
    }
    return @()
}

function Record-RestartEvent {
    $history = Get-RestartHistory
    $nowStr = (Get-Date).ToString("o")
    $history += $nowStr
    $obj = [ordered]@{
        last_restart = $nowStr
        total_recent = $history.Count
        restart_timestamps = $history
    }
    $obj | ConvertTo-Json | Out-File -FilePath $RestartStateFile -Encoding utf8
}

function Check-BackendHealth {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (!$conn) { return $false }
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 3 -ErrorAction Stop
        return ($resp.status -in @("healthy", "ok", "degraded"))
    } catch {
        return $false
    }
}

function Check-TunnelProcess {
    $pidFile = Join-Path $LogsDir "gari_tunnel.pid"
    if (Test-Path $pidFile) {
        try {
            $tPid = (Get-Content $pidFile -Raw).Trim()
            if ($tPid -match '^\d+$') {
                $proc = Get-Process -Id ([int]$tPid) -ErrorAction SilentlyContinue
                if ($proc -and $proc.ProcessName -eq "cloudflared") { return $true }
            }
        } catch {}
    }
    # Fallback check for GARI-owned cloudflared forwarding to port 8000
    try {
        $cf = Get-CimInstance Win32_Process -Filter "Name = 'cloudflared.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -match "$Port" }
        if ($cf) { return $true }
    } catch {}
    return $false
}

Write-SessionLog "INFO" "Session-scoped Watchdog started (PID: $PID, Sweep: ${IntervalSeconds}s)."

try {
    while ($true) {
        # Check for stop signal
        if (Test-Path $StopSignalFile) {
            Write-SessionLog "INFO" "Stop signal detected. Exiting watchdog loop."
            break
        }

        # Check if backend PID file exists; if user stopped backend, exit
        $backendPidFile = Join-Path $LogsDir "gari_backend.pid"
        if (!(Test-Path $backendPidFile)) {
            Write-SessionLog "INFO" "gari_backend.pid not found. Services assumed stopped. Exiting watchdog."
            break
        }

        # 1. Health check Backend
        $backendOk = Check-BackendHealth
        if (!$backendOk) {
            Write-SessionLog "WARN" "FastAPI backend is unresponsive on port $Port."
            $history = Get-RestartHistory
            if ($history.Count -ge $MaxRestartsInWindow) {
                Write-SessionLog "ERROR" "CRASH LOOP PREVENTED: Backend restarted $MaxRestartsInWindow times in $WindowMinutes min. Halting auto-restart."
            } else {
                Record-RestartEvent
                Write-SessionLog "WARN" "Auto-recovering backend (Attempt $($history.Count + 1) of $MaxRestartsInWindow)..."
                
                # Check and kill zombie on port 8000
                $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
                if ($conn) {
                    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
                    Start-Sleep -Seconds 2
                }

                # Restart backend via run_ai_worker.py
                $pyBin = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
                if (Test-Path $pyBin) {
                    $logFile = Join-Path $LogsDir "gari_backend.log"
                    $errFile = Join-Path $LogsDir "gari_backend_err.log"
                    $proc = Start-Process -FilePath $pyBin -ArgumentList "scripts\run_ai_worker.py" -WorkingDirectory $ProjectRoot -PassThru -NoNewWindow -RedirectStandardOutput $logFile -RedirectStandardError $errFile
                    $proc.Id | Out-File -FilePath $backendPidFile -Encoding ascii -Force
                    Write-SessionLog "SUCCESS" "Backend re-spawned with PID $($proc.Id)."
                }
            }
        }

        # 2. Check Tunnel
        $tunnelPidFile = Join-Path $LogsDir "gari_tunnel.pid"
        if (Test-Path $tunnelPidFile) {
            $tunnelOk = Check-TunnelProcess
            if (!$tunnelOk) {
                Write-SessionLog "WARN" "Cloudflare Tunnel is dead. Attempting re-launch..."
                $cfBin = Join-Path $ProjectRoot "cloudflared.exe"
                if (Test-Path $cfBin) {
                    $cfLog = Join-Path $LogsDir "cloudflared.log"
                    $cfProc = Start-Process -FilePath $cfBin -ArgumentList "tunnel --url http://127.0.0.1:$Port --protocol http2 --no-autoupdate" -WorkingDirectory $ProjectRoot -PassThru -NoNewWindow -RedirectStandardError $cfLog
                    $cfProc.Id | Out-File -FilePath $tunnelPidFile -Encoding ascii -Force
                    Write-SessionLog "SUCCESS" "Tunnel re-spawned with PID $($cfProc.Id)."
                }
            }
        }

        Start-Sleep -Seconds $IntervalSeconds
    }
} finally {
    Cleanup-Watchdog
}
