"""
GARI AgriTech — Dedicated AI Inference Worker Daemon (Preview Environment)
File: scripts/run_ai_worker_preview.py
Purpose: Launches isolated Preview AI Worker with enforced database isolation against Production.
"""
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

# 1. Enforce Preview Environment
os.environ["APP_ENV"] = "preview"
os.environ["ENVIRONMENT"] = "preview"
os.environ["GARI_ENV"] = "preview"

# Preview server port (defaults to 8001 to permit side-by-side execution with Prod on 8000)
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PREVIEW_PORT", os.getenv("PORT", "8001")))

# 2. Strict Pre-Flight Isolation Verification
import gari_db_config

runtime_env = gari_db_config.get_runtime_environment()
resolved_db = gari_db_config.get_database_path()

if runtime_env != "preview":
    raise RuntimeError(f"[FATAL PREVIEW BOOT] Invalid runtime environment: '{runtime_env}'. Expected 'preview'.")

if resolved_db == gari_db_config.PROD_DB_PATH:
    raise RuntimeError(
        f"[FATAL PREVIEW BOOT - DATA ISOLATION BREACH] Preview runner resolved to Production DB: {resolved_db}!\n"
        "Preview process MUST NEVER connect to the active production database."
    )

if resolved_db != gari_db_config.PREVIEW_DB_PATH:
    # Unless an explicit custom preview DB was specified via DATABASE_PATH
    if not os.getenv("DATABASE_PATH"):
        raise RuntimeError(
            f"[FATAL PREVIEW BOOT] Unexpected preview database path: {resolved_db}. "
            f"Expected {gari_db_config.PREVIEW_DB_PATH}."
        )

# 3. Environment Secrets and Worker Parameters
if not os.environ.get("SESSION_SECRET") or len(os.environ.get("SESSION_SECRET", "")) < 32:
    os.environ["SESSION_SECRET"] = "gari_preview_session_secret_key_32_chars_minimum_2026_preview"
if not os.environ.get("JWT_SECRET") or len(os.environ.get("JWT_SECRET", "")) < 32:
    os.environ["JWT_SECRET"] = "gari_preview_jwt_secret_key_32_chars_minimum_2026_preview"

os.environ["MODEL_PRELOAD_ENABLED"] = "true"
os.environ["MODEL_IDLE_TIMEOUT_SECONDS"] = "86400"
os.environ["INFERENCE_TIMEOUT_SECONDS"] = "60"
os.environ["GARI_ALLOW_ORIGINS"] = "https://gari-team.vercel.app,http://localhost:8001,http://127.0.0.1:8001,http://localhost:8000,http://127.0.0.1:8000"

import uvicorn

if __name__ == "__main__":
    print(f"[*] Starting GARI AI Worker [PREVIEW ENVIRONMENT] from {ROOT_DIR}")
    print(f"[*] Runtime Environment: {runtime_env}")
    print(f"[*] Authoritative Database: {resolved_db}")
    print(f"[*] Bound Host/Port: {HOST}:{PORT}")
    print(f"[*] Production Isolation Guard: ACTIVE & ENFORCED")
    uvicorn.run("api_server:app", host=HOST, port=PORT, log_level="info", access_log=True)
