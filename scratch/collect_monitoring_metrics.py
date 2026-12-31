"""
GARI Phase 2.4 — Monitoring Snapshot Generator
Collects:
- Worker availability & process uptime
- Tunnel availability & latency
- API success/error rates
- Inference latency distribution
- Model loading status & memory footprint
- Last successful diagnosis metadata
- Host system resource utilization (CPU, RAM, Disk)
"""

import sys
import os
import time
import json
import sqlite3
import psutil
from pathlib import Path
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "database" / "disease_detector.db"

def collect_metrics():
    t_now = time.time()
    snapshot = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "epoch": t_now,
        "worker": {},
        "tunnel": {},
        "api_metrics": {},
        "model_runtime": {},
        "last_diagnosis": {},
        "host_resources": {}
    }

    # 1. Host Resources
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(str(PROJECT_ROOT))
    snapshot["host_resources"] = {
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "cpu_count": psutil.cpu_count(logical=True),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_available_gb": round(mem.available / (1024**3), 2),
        "ram_percent": mem.percent,
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "disk_free_gb": round(disk.free / (1024**3), 2),
        "disk_percent": disk.percent
    }

    # 2. Worker Availability
    try:
        t0 = time.perf_counter()
        req = urllib.request.Request("http://127.0.0.1:8000/api/health", headers={"User-Agent": "Gari-Monitor"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            dur_ms = round((time.perf_counter() - t0) * 1000, 2)
            data = json.loads(resp.read().decode())
            snapshot["worker"] = {
                "status": "ONLINE",
                "http_code": resp.status,
                "latency_ms": dur_ms,
                "service": data.get("service"),
                "version": data.get("version"),
                "environment": data.get("environment"),
                "services": data.get("services")
            }
    except Exception as e:
        snapshot["worker"] = {"status": "OFFLINE", "error": str(e)}

    # 3. Tunnel Availability
    tunnel_url = None
    tunnel_url_file = PROJECT_ROOT / "logs" / "gari_tunnel_url.txt"
    if tunnel_url_file.exists():
        tunnel_url = tunnel_url_file.read_text().strip()
    if not tunnel_url:
        tunnel_url = "https://rap-assess-tours-emails.trycloudflare.com"

    try:
        t0 = time.perf_counter()
        req = urllib.request.Request(f"{tunnel_url}/api/health", headers={"User-Agent": "Gari-Monitor"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            dur_ms = round((time.perf_counter() - t0) * 1000, 2)
            data = json.loads(resp.read().decode())
            snapshot["tunnel"] = {
                "status": "CONNECTED",
                "url": tunnel_url,
                "http_code": resp.status,
                "latency_ms": dur_ms,
                "healthy": data.get("status") in ("healthy", "ok")
            }
    except Exception as e:
        snapshot["tunnel"] = {"status": "DEGRADED", "url": tunnel_url, "error": str(e)}

    # 4. Model Loading Status & Active Models
    try:
        req = urllib.request.Request("http://127.0.0.1:8000/api/models", headers={"User-Agent": "Gari-Monitor"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())
            models = data.get("models", [])
            loaded_models = [m for m in models if m.get("is_loaded")]
            snapshot["model_runtime"] = {
                "total_registered": len(models),
                "active_loaded_count": len(loaded_models),
                "loaded_models": [m.get("crop_id") for m in loaded_models],
                "device": data.get("device"),
                "cuda_available": data.get("cuda_available")
            }
    except Exception as e:
        snapshot["model_runtime"] = {"error": str(e)}

    # 5. Database: Last Successful Diagnosis & Metrics
    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(DB_PATH), timeout=3.0)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            # Last diagnosis
            cur.execute("""
                SELECT id, crop_id, crop_name, predicted_disease, confidence_percent, created_at, diagnosis_status
                FROM diagnoses 
                ORDER BY id DESC LIMIT 1
            """)
            last_row = cur.fetchone()
            if last_row:
                snapshot["last_diagnosis"] = dict(last_row)

            # Total diagnoses count
            cur.execute("SELECT count(*) as total FROM diagnoses")
            total_diag = cur.fetchone()["total"]

            # Count by diagnosis_status
            cur.execute("SELECT diagnosis_status, count(*) as count FROM diagnoses GROUP BY diagnosis_status")
            status_counts = {r["diagnosis_status"]: r["count"] for r in cur.fetchall()}

            snapshot["api_metrics"] = {
                "total_recorded_diagnoses": total_diag,
                "status_breakdown": status_counts,
                "completed_count": status_counts.get("completed", 0),
                "estimated_success_rate": round((status_counts.get("completed", 0) / max(total_diag, 1)) * 100, 2)
            }
            conn.close()
        except Exception as e:
            snapshot["database_error"] = str(e)

    out_file = PROJECT_ROOT / "scratch" / "monitoring_snapshot.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)
    
    print(json.dumps(snapshot, indent=2, ensure_ascii=False))
    print(f"\n[+] Monitoring snapshot written to {out_file}")

if __name__ == "__main__":
    collect_metrics()
