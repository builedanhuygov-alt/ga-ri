import psycopg2
import urllib.request
import json
import secrets
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta

def get_db_url():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url and Path(".env.local").exists():
        with open(".env.local", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("DATABASE_URL="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return db_url


def main():
    db_url = get_db_url()
    conn = psycopg2.connect(db_url)
    c = conn.cursor()

    # Find user 6 (huy175209@gmail.com)
    c.execute("SELECT id, email, account_type FROM users WHERE email = 'huy175209@gmail.com'")
    user = c.fetchone()
    print("User found:", user)

    # Create a test session
    session_token = "admin_test_" + secrets.token_hex(24)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=2)

    import hashlib
    token_hash = hashlib.sha256(session_token.encode("utf-8")).hexdigest()

    c.execute("""
        INSERT INTO sessions (user_id, token_hash, expires_at, created_at, last_seen_at)
        VALUES (%s, %s, %s, %s, %s)
    """, (user[0], token_hash, expires_at, datetime.now(timezone.utc), datetime.now(timezone.utc)))
    conn.commit()
    print("Created test session in Neon:", session_token[:20] + "...")

    # Now call http://127.0.0.1:8000/api/admin/infrastructure/status with Cookie
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/admin/infrastructure/status",
        headers={"Cookie": f"gari_session={session_token}"}
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        print("\n--- ADMIN INFRASTRUCTURE STATUS RESPONSE ---")
        print("HTTP Status:", resp.status)
        print("Success:", data.get("success"))
        print("Overall Status:", data.get("overall_status"))
        print("Overall Label:", data.get("overall_label"))
        print("Providers:", list(data.get("providers", {}).keys()))
        neon = data.get("providers", {}).get("neon", {})
        print("Neon Latency:", neon.get("latency_ms"), "ms, Status:", neon.get("status"))
        worker = data.get("providers", {}).get("ai_worker_windows", {})
        print("Worker Port:", worker.get("port"), "Models:", worker.get("models_verified"), "Status:", worker.get("status"))

if __name__ == "__main__":
    main()
