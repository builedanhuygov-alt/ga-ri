"""
GARI AI LAB — Durable Idempotency & Transaction Consistency Engine (gari_idempotency.py)
Phase 3.5H.3: Atomic Quota Deduction, Monotonic Fencing Tokens & RFC 9110 Payload Integrity

Core Guarantees:
1. Monotonic Fencing Tokens: Every claim and stale takeover increments `fencing_token`.
   Only the worker holding the latest fencing token can complete the request or deduct quota.
   Late workers are blocked from overwriting state (StaleOwnershipError).
2. RFC 9110 Payload Integrity: Same key with matching hash replays cached response.
   Same key with mismatched payload raises PAYLOAD_MISMATCH (HTTP 422).
3. Atomic Quota Binding: Quota deduction and idempotency completion are executed
   within a SINGLE SQLite transaction. A process crash rolls back both atomically.
4. Accurate Quota State: `quota_deducted` accurately records whether quota was decremented.
5. Multi-Tenant Key Isolation: All keys namespaced by client_identifier.
6. Test Isolation: Supports custom `db_path` to avoid polluting the active database.
"""

import json
import logging
import sqlite3
import threading
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("gari_idempotency")

import gari_db_config

_IDEMPOTENCY_LOCK = threading.RLock()
STALE_THRESHOLD_SECONDS = 30.0


class StaleOwnershipError(Exception):
    """Raised when a worker attempts to update an idempotency record after losing ownership."""
    pass


class PayloadMismatchError(Exception):
    """Raised when an idempotency key is reused with a different request payload."""
    pass


def get_db_path() -> Path:
    return gari_db_config.get_database_path()


def __getattr__(name: str) -> Any:
    if name in ("DEFAULT_DB_PATH", "DB_PATH"):
        return gari_db_config.get_database_path()
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


def get_db_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    return gari_db_config.get_connection(db_path=db_path)


def init_idempotency_database(db_path: Optional[str] = None) -> None:
    """Ensure idempotency_records table exists with proper indexes and fencing_token."""
    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS idempotency_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                idempotency_key TEXT UNIQUE NOT NULL,
                client_identifier TEXT NOT NULL,
                user_id INTEGER,
                request_hash TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('PROCESSING', 'COMPLETED', 'FAILED')),
                fencing_token INTEGER NOT NULL DEFAULT 1,
                response_json TEXT,
                quota_deducted BOOLEAN NOT NULL DEFAULT 0,
                error_message TEXT,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at DATETIME
            );
            """)
            
            # Safe schema upgrade: add fencing_token column if missing
            cursor.execute("PRAGMA table_info(idempotency_records)")
            columns = [col["name"] for col in cursor.fetchall()]
            if "fencing_token" not in columns:
                cursor.execute("ALTER TABLE idempotency_records ADD COLUMN fencing_token INTEGER NOT NULL DEFAULT 1")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_idempotency_key ON idempotency_records(idempotency_key);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_idempotency_client ON idempotency_records(client_identifier);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_idempotency_created ON idempotency_records(created_at);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_idempotency_fencing ON idempotency_records(idempotency_key, fencing_token);")
            conn.commit()


# Initialize default database table
init_idempotency_database()


def compute_normalized_request_hash(data: bytes, crop: Optional[str] = None, mode: Optional[str] = None) -> str:
    """
    Computes a canonical SHA-256 hash across all parameters that affect inference:
    Image binary content, target crop hint, and operational mode.
    """
    norm_crop = (crop or "").strip().lower()
    norm_mode = (mode or "").strip().lower()
    img_sha = hashlib.sha256(data).hexdigest()
    combined = f"{img_sha}:{norm_crop}:{norm_mode}".encode("utf-8")
    return hashlib.sha256(combined).hexdigest()[:32]


def resolve_idempotency_key(
    client_identifier: str,
    raw_key: Optional[str] = None,
    img_hash: Optional[str] = None,
    crop: Optional[str] = None
) -> str:
    """
    Constructs a globally unique, namespaced idempotency key.
    Prepending client_identifier guarantees strict multi-tenant isolation.
    """
    clean_client = (client_identifier or "guest_anonymous").strip()
    if raw_key and str(raw_key).strip():
        safe_raw = "".join(c for c in str(raw_key).strip() if c.isalnum() or c in "-_")[:64]
        if safe_raw:
            return f"{clean_client}:key:{safe_raw}"
    
    # Deterministic fallback based on crop and image content hash
    safe_crop = "".join(c for c in str(crop or "auto").strip().lower() if c.isalnum() or c in "-_")[:32]
    safe_hash = str(img_hash or "nohash")[:32]
    return f"{clean_client}:auto:{safe_crop}:{safe_hash}"


def begin_or_get_idempotency(
    idempotency_key: str,
    client_identifier: str,
    user_id: Optional[int] = None,
    request_hash: str = "",
    stale_threshold_seconds: float = STALE_THRESHOLD_SECONDS,
    db_path: Optional[str] = None
) -> Tuple[str, Optional[Dict[str, Any]], int]:
    """
    Atomically claims a request as PROCESSING with a fencing token, or returns existing state.

    Returns:
    - ("NEW", None, fencing_token): Fresh request claimed. Token = 1.
    - ("COMPLETED", response_data, fencing_token): Already finished; returns cached replay.
    - ("IN_PROGRESS", None, fencing_token): Another thread is actively processing (<30s).
    - ("RETRY_STALE", None, new_token): Previous worker hung or crashed (>30s). Token incremented.
    - ("RETRY_FAILED", None, new_token): Previous attempt failed; retry allowed. Token incremented.
    - ("PAYLOAD_MISMATCH", None, fencing_token): Reused key with different request_hash (RFC 9110).
    """
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%d %H:%M:%S")

    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT status, response_json, updated_at, quota_deducted, request_hash, fencing_token
            FROM idempotency_records WHERE idempotency_key = ?
            """, (idempotency_key,))
            row = cursor.fetchone()

            if not row:
                # Fresh request: insert PROCESSING with fencing_token = 1
                cursor.execute("""
                INSERT INTO idempotency_records (
                    idempotency_key, client_identifier, user_id, request_hash, status,
                    fencing_token, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'PROCESSING', 1, ?, ?)
                """, (idempotency_key, client_identifier, user_id, request_hash, now_iso, now_iso))
                conn.commit()
                return "NEW", None, 1

            status = row["status"]
            response_json = row["response_json"]
            updated_at_str = row["updated_at"]
            stored_hash = row["request_hash"]
            current_token = row["fencing_token"] or 1

            # RFC 9110 Payload Integrity: Reject if same key is reused with different request_hash
            if request_hash and stored_hash and request_hash != stored_hash:
                logger.warning(
                    "Idempotency key %s reused with mismatched request_hash (stored=%s, incoming=%s)",
                    idempotency_key, stored_hash, request_hash
                )
                return "PAYLOAD_MISMATCH", None, current_token

            if status == "COMPLETED":
                try:
                    data = json.loads(response_json) if response_json else {}
                    return "COMPLETED", data, current_token
                except Exception as e:
                    logger.warning("Failed to decode cached response_json for %s: %s", idempotency_key, e)
                    new_token = current_token + 1
                    cursor.execute("""
                    UPDATE idempotency_records
                    SET status = 'PROCESSING', fencing_token = ?, updated_at = ?
                    WHERE idempotency_key = ? AND fencing_token = ?
                    """, (new_token, now_iso, idempotency_key, current_token))
                    conn.commit()
                    return "RETRY_CORRUPT", None, new_token

            if status == "PROCESSING":
                try:
                    updated_dt = datetime.strptime(updated_at_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    elapsed = (now_utc - updated_dt).total_seconds()
                except Exception:
                    elapsed = 0.0

                if elapsed < stale_threshold_seconds:
                    return "IN_PROGRESS", None, current_token
                else:
                    new_token = current_token + 1
                    logger.warning(
                        "Taking over stale PROCESSING idempotency record %s (elapsed=%.1fs, old_token=%d, new_token=%d)",
                        idempotency_key, elapsed, current_token, new_token
                    )
                    cursor.execute("""
                    UPDATE idempotency_records
                    SET status = 'PROCESSING', fencing_token = ?, updated_at = ?
                    WHERE idempotency_key = ? AND fencing_token = ?
                    """, (new_token, now_iso, idempotency_key, current_token))
                    conn.commit()
                    return "RETRY_STALE", None, new_token

            if status == "FAILED":
                new_token = current_token + 1
                cursor.execute("""
                UPDATE idempotency_records
                SET status = 'PROCESSING', fencing_token = ?, error_message = NULL, updated_at = ?
                WHERE idempotency_key = ? AND fencing_token = ?
                """, (new_token, now_iso, idempotency_key, current_token))
                conn.commit()
                return "RETRY_FAILED", None, new_token

            return "NEW", None, 1


def atomic_deduct_and_complete(
    idempotency_key: str,
    fencing_token: int,
    client_identifier: str,
    user_id: Optional[int],
    is_vip: bool,
    response_data: Dict[str, Any],
    diagnosis_data: Optional[Dict[str, Any]] = None,
    deduct_quota: bool = True,
    db_path: Optional[str] = None
) -> Tuple[bool, Dict[str, Any]]:
    """
    Executes Quota Deduction AND Idempotency Completion within a SINGLE SQLite Transaction.
    Guarantees:
    - Atomicity: Both updates commit together or roll back on crash.
    - Fencing: If another worker took over, update fails with StaleOwnershipError.
    """
    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.strftime("%Y-%m-%d %H:%M:%S")
    serialized_response = json.dumps(response_data, ensure_ascii=False)

    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()

            # 1. Verify that worker still owns the fencing token and record is still PROCESSING
            cursor.execute("""
            SELECT status, fencing_token FROM idempotency_records
            WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
            """, (idempotency_key, fencing_token))
            row = cursor.fetchone()

            if not row:
                raise StaleOwnershipError(
                    f"Worker lost ownership for key '{idempotency_key}' (token {fencing_token} expired or superseded)."
                )

            # 2. Save Diagnosis Record inside the SAME Transaction (Only if Fencing Token is Valid)
            saved_diag_id = None
            if diagnosis_data:
                import gari_database
                diag_record = gari_database.save_diagnosis(
                    data=diagnosis_data,
                    user_id=user_id,
                    conn=conn
                )
                saved_diag_id = diag_record.get("id") or diag_record.get("diagnosis_id")
                if saved_diag_id:
                    response_data["id"] = saved_diag_id
                    response_data["saved_diagnosis_id"] = saved_diag_id
                    response_data["diagnosis_id"] = saved_diag_id
                    response_data["farm_plot_id"] = diagnosis_data.get("farm_plot_id")
                    response_data["actor_user_id"] = user_id
                    response_data["organization_id"] = diagnosis_data.get("organization_id")
                    response_data["model_version"] = diag_record.get("model_version", "2026.1")

            # 3. Atomic quota deduction inside the SAME transaction. VIP model
            # entitlement does not imply a quota exemption; only unlimited plans
            # (quota_limit=-1) skip metering. The conditional UPDATE enforces the
            # limit even when concurrent requests all passed preflight.
            quota_deducted_val = 0
            quota_exhausted = False
            if deduct_quota:
                cursor.execute(
                    "SELECT quota_limit, used_count FROM user_quotas WHERE client_identifier = ?",
                    (client_identifier,),
                )
                q_row = cursor.fetchone()
                if not q_row:
                    # Preflight is responsible for initializing the entitlement
                    # record. Missing state must fail closed, not mint a free turn.
                    quota_exhausted = True
                else:
                    limit = q_row["quota_limit"]
                    if limit == -1:
                        cursor.execute("""
                        UPDATE user_quotas
                        SET used_count = used_count + 1,
                            last_used_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE client_identifier = ?
                        """, (client_identifier,))
                        quota_deducted_val = cursor.rowcount == 1
                    else:
                        cursor.execute("""
                        UPDATE user_quotas
                        SET used_count = used_count + 1,
                            last_used_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE client_identifier = ? AND used_count < quota_limit
                        """, (client_identifier,))
                        quota_deducted_val = cursor.rowcount == 1
                    quota_exhausted = not quota_deducted_val

            if quota_exhausted:
                # Roll back diagnosis write and leave idempotency PROCESSING for
                # the handler's failure path; never return a successful free turn.
                conn.rollback()
                return False, {"quota_exhausted": True, "can_classify": False}

            response_data["quota_deducted"] = bool(quota_deducted_val)
            cursor.execute(
                "SELECT quota_limit, used_count FROM user_quotas WHERE client_identifier = ?",
                (client_identifier,),
            )
            final_q = cursor.fetchone()
            if final_q and deduct_quota:
                limit = final_q["quota_limit"]
                used = final_q["used_count"]
                response_data["quota"] = {
                    "quota_limit": None if limit == -1 else limit,
                    "used_count": used,
                    "remaining": None if limit == -1 else max(0, limit - used),
                    "is_unlimited": limit == -1,
                    "can_classify": limit == -1 or used < limit,
                }

            # 4. Update idempotency_records to COMPLETED with serialized response.
            serialized_response = json.dumps(response_data, ensure_ascii=False)

            cursor.execute("""
            UPDATE idempotency_records
            SET status = 'COMPLETED',
                response_json = ?,
                quota_deducted = ?,
                completed_at = ?,
                updated_at = ?
            WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
            """, (serialized_response, quota_deducted_val, now_iso, now_iso, idempotency_key, fencing_token))

            if cursor.rowcount == 0:
                raise StaleOwnershipError(
                    f"Concurrent collision on complete for key '{idempotency_key}'."
                )

            # Retrieve final quota for response
            cursor.execute("SELECT quota_limit, used_count FROM user_quotas WHERE client_identifier = ?", (client_identifier,))
            final_q = cursor.fetchone()
            used = final_q["used_count"] if final_q else 1
            q_limit = final_q["quota_limit"] if final_q else 5
            remaining = max(0, q_limit - used) if q_limit != -1 else 9999

            conn.commit()
            return True, {
                "used_count": used,
                "quota_limit": q_limit,
                "remaining": remaining,
                "can_classify": remaining > 0 or q_limit == -1,
                "saved_diagnosis_id": saved_diag_id
            }


def complete_idempotency(
    idempotency_key: str,
    fencing_token: int,
    response_data: Dict[str, Any],
    quota_deducted: bool = False,
    db_path: Optional[str] = None
) -> bool:
    """
    Marks request as COMPLETED when quota was already handled or not needed (e.g. non-leaf optical rejection).
    Verifies fencing token to block superseded workers from overwriting state.
    """
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
            UPDATE idempotency_records
            SET status = 'COMPLETED',
                response_json = ?,
                quota_deducted = ?,
                completed_at = ?,
                updated_at = ?
            WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
            """, (json.dumps(response_data, ensure_ascii=False), 1 if quota_deducted else 0, now_iso, now_iso, idempotency_key, fencing_token))
            conn.commit()
            return cursor.rowcount > 0


def fail_idempotency(
    idempotency_key: str,
    fencing_token: Optional[int] = None,
    error_message: str = "",
    quota_deducted: bool = False,
    db_path: Optional[str] = None
) -> bool:
    """Marks request as FAILED while accurately recording whether quota was actually deducted."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            if fencing_token is not None:
                cursor.execute("""
                UPDATE idempotency_records
                SET status = 'FAILED',
                    error_message = ?,
                    quota_deducted = ?,
                    updated_at = ?
                WHERE idempotency_key = ? AND fencing_token = ? AND status = 'PROCESSING'
                """, (str(error_message)[:500], 1 if quota_deducted else 0, now_iso, idempotency_key, fencing_token))
            else:
                cursor.execute("""
                UPDATE idempotency_records
                SET status = 'FAILED',
                    error_message = ?,
                    quota_deducted = ?,
                    updated_at = ?
                WHERE idempotency_key = ? AND status = 'PROCESSING'
                """, (str(error_message)[:500], 1 if quota_deducted else 0, now_iso, idempotency_key))
            conn.commit()
            return cursor.rowcount > 0


def get_idempotency_record(idempotency_key: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Inspects raw persistent state for testing and forensic audit."""
    with _IDEMPOTENCY_LOCK:
        with get_db_connection(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM idempotency_records WHERE idempotency_key = ?", (idempotency_key,))
            row = cursor.fetchone()
            return dict(row) if row else None
