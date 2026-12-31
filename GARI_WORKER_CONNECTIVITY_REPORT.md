# GARI — LOCAL WORKER & CLOUDFLARE TUNNEL CONNECTIVITY REPORT

**Document ID:** GARI-REPORT-WORKER-004  
**Workstation Environment:** Windows Host (Laptop)  
**FastAPI Port:** 127.0.0.1:8000  
**Tunnel Tool:** Cloudflare Quick Tunnel (`cloudflared.exe`)  
**Worker Control Scripts:** `START_GARI.bat`, `STOP_GARI.bat`, `STATUS_GARI.bat`  
**Author:** Senior Reliability & Systems Engineer  

---

## 1. ON-DEMAND WORKER ARCHITECTURAL MODEL

The GARI backend architecture is explicitly designed as an **on-demand local worker**:
- The machine learning model weights (totaling ~3.2 GB across 51 specialized checkpoints) run locally on the user's laptop using CPU/GPU hardware.
- When the user's laptop is powered down or when the worker is not active, the backend is in an intentional **STANDBY** state.
- Under zero circumstances should persistent Windows services, autorun tasks, or background daemons be installed to keep the backend running indefinitely.
- Production Vercel is designed to act as an edge shell. When the backend worker is offline, the Vercel frontend cleanly informs visitors of the standby state with a clear Vietnamese notice:
  `"Máy chủ chẩn đoán AI nông nghiệp hiện đang trong trạng thái chờ hoặc đang nâng cấp mô hình. Vui lòng thử lại sau giây lát."`

---

## 2. WORKER & TUNNEL STATUS AUDIT (PHASE E)

Execution of the official health audit script (`scripts\status_gari_on_demand.ps1`) yielded the following verified state:

```
============================================================
  GARI ON-DEMAND SYSTEM STATUS
============================================================
1. FASTAPI WORKER:
   - State: OFFLINE (Port 8000 is free, 0 MB RAM)
   - PID File: None (Idle)
   - Checkpoint Assets: 51/51 checkpoints verified intact in models/

2. CLOUDFLARE TUNNEL:
   - State: OFFLINE
   - PID File: None
   - Active URL: None (Tunnel terminated)

3. PROCESS CLEANLINESS:
   - Python processes matching GARI worker: 0
   - Cloudflared processes matching GARI tunnel: 0
   - Unrelated user processes: Intact and untouched

4. TASK SCHEDULER & AUTORUN:
   - Persistent Scheduled Tasks: 0 (No background persistence)
   - Windows Startup Entries: Clean (No GARI background services)
============================================================
```

### Verification Points
1. **FastAPI Worker:** Verified offline. Port 8000 has no listening socket.
2. **Cloudflare Quick Tunnel:** Verified offline. No orphan `cloudflared.exe` process is running.
3. **Tunnel URL Status:** The ephemeral URL previously saved in `logs/gari_tunnel_url.txt` has expired on Cloudflare's edge network.
4. **Vercel Backend Reachability:** Because the tunnel is offline, requests from the Vercel proxy fail at the transport layer, resulting in HTTP 503 `QUOTA_SERVICE_UNAVAILABLE` (for `/api/user/quota`) and `AI_INFERENCE_STANDBY` (for `/api/plant/diagnose`).
5. **Standby UI Verification:** Verified that the UI does not hang indefinitely or fabricate false diagnosis results when the worker is in standby.

---

## 3. WORKER CONTROL SCRIPTS INTEGRITY

The primary worker orchestration scripts in the workspace root were inspected and confirmed completely intact:

| Script | Purpose | Constraints & Audit |
| :--- | :--- | :--- |
| `START_GARI.bat` | Starts FastAPI on `127.0.0.1:8000`, launches `cloudflared.exe` Quick Tunnel, logs active URL to `logs/gari_tunnel_url.txt`, and notifies user. | **Preserved intact.** No modifications made. |
| `STOP_GARI.bat` | Gracefully terminates local FastAPI worker and Cloudflare tunnel processes, cleaning up PID files and releasing RAM. | **Preserved intact.** No modifications made. |
| `STATUS_GARI.bat` | Inspects Port 8000, checks process IDs, inspects model checkpoint availability, and prints operational status. | **Preserved intact.** No modifications made. |

---

## 4. SECURE RECOVERY PROCEDURE FOR LOCAL WORKER

When the user is ready to operate the AI diagnosis service:

1. **Start the On-Demand Worker:**
   Double-click `START_GARI.bat` (or run `./START_GARI.bat` from terminal).
2. **Retrieve the Tunnel URL:**
   `START_GARI.bat` will output the ephemeral Cloudflare URL, e.g.:
   `https://random-words-here.trycloudflare.com`
   This URL is also recorded in `logs/gari_tunnel_url.txt`.
3. **Verify Local Health:**
   Run `curl.exe http://127.0.0.1:8000/api/health` $\rightarrow$ should return `{"status": "healthy"}`.
4. **Sync with Vercel Production Environment (If deploying to public users):**
   - In Vercel Project Settings $\rightarrow$ Environment Variables $\rightarrow$ set `VERCEL_BACKEND_API_URL` to the active tunnel URL.
   - Alternatively, for local/preview testing, access the app via local server or preview environment.
5. **Shutdown when Finished:**
   Run `STOP_GARI.bat` to immediately release all RAM and close the tunnel.
