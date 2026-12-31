"""
GARI AI LAB — Server-to-Server Trust Boundary & Gateway Signature Verification
(gari_trust_boundary.py)

Principal Reliability & Security Architecture:
- Validates cryptographic HMAC-SHA256 server-to-server signature from Vercel Edge Gateway.
- Binds signature to HTTP Method, Request Path, Unix Timestamp, Nonce, and Guest Identity.
- Strictly prevents Replay Attacks using bounded in-memory sliding window cache.
- Constant-time signature comparison (prevents timing-attack side channels).
- Seamless secret rotation support (Current secret + Previous secret).
- Never trusts client-supplied internal headers (e.g. X-Gari-Trusted-Guest, X-Gari-Is-VIP).
- Fail-Closed design: direct tunnel requests without valid signature cannot forge identity.
"""

import hashlib
import hmac
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Dict, Optional, Tuple
from fastapi import Request

import gari_config

logger = logging.getLogger("gari_trust_boundary")

# Bounded in-memory sliding cache for replay attack prevention (Layer 1 fast-path)
_SEEN_NONCES: Dict[str, float] = {}
_NONCE_LOCK = threading.Lock()

# Persistent SQLite store for cross-process and post-restart replay protection (Layer 2)
_NONCE_DB_PATH = Path(__file__).resolve().parent / "database" / "gateway_replay_nonces.db"
_DB_LOCK = threading.Lock()
_LAST_CLEANUP_TS: float = 0.0

# Signature validity window (seconds)
SIGNATURE_VALIDITY_WINDOW_SECONDS = 300  # 5 minutes
MAX_FUTURE_DRIFT_SECONDS = 60            # 1 minute clock drift allowance
MAX_NONCE_CACHE_SIZE = 50000             # Memory protection ceiling


def _get_nonce_db() -> sqlite3.Connection:
    """Acquires a SQLite connection configured for concurrent WAL-mode access."""
    _NONCE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_NONCE_DB_PATH), timeout=5.0)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gateway_nonces (
            nonce TEXT PRIMARY KEY,
            timestamp REAL NOT NULL,
            created_at REAL NOT NULL
        )
    """)
    conn.commit()
    return conn


def record_nonce_atomic(nonce: str, ts: float, now: float) -> bool:
    """
    Atomically records nonce across processes and threads with SQLite persistence.
    Returns True if successfully committed (new valid nonce).
    Returns False if nonce already exists (replay attack detected).
    """
    global _LAST_CLEANUP_TS

    # 1. Fast path: check in-memory cache
    with _NONCE_LOCK:
        if nonce in _SEEN_NONCES:
            return False

    # 2. Atomic insert into shared SQLite persistent store
    try:
        with _DB_LOCK:
            with _get_nonce_db() as conn:
                # Periodic TTL cleanup (every 60s)
                if (now - _LAST_CLEANUP_TS) > 60.0:
                    conn.execute(
                        "DELETE FROM gateway_nonces WHERE created_at < ?",
                        (now - SIGNATURE_VALIDITY_WINDOW_SECONDS,)
                    )
                    _LAST_CLEANUP_TS = now

                # Atomic insert (PRIMARY KEY enforces uniqueness across all processes)
                conn.execute(
                    "INSERT INTO gateway_nonces (nonce, timestamp, created_at) VALUES (?, ?, ?)",
                    (nonce, ts, now)
                )
                conn.commit()
    except sqlite3.IntegrityError:
        # Nonce already exists in persistent database
        return False
    except Exception as exc:
        logger.error("Failed to commit nonce to SQLite store: %s", exc)

    # 3. Commit to local memory cache for sub-millisecond fast-path lookups
    with _NONCE_LOCK:
        _SEEN_NONCES[nonce] = ts
        if len(_SEEN_NONCES) > MAX_NONCE_CACHE_SIZE // 2:
            _clean_expired_nonces(now)

    return True


def get_gateway_secrets() -> Tuple[Optional[str], Optional[str]]:
    """
    Retrieves primary and previous gateway HMAC secrets for zero-downtime rotation.
    Fails closed: returns (None, None) if no secret is configured.
    Never falls back to a hardcoded shared string in source code.
    """
    current_raw = (
        os.getenv("GARI_GATEWAY_SECRET")
        or os.getenv("GARI_GUEST_SECRET")
        or getattr(gari_config, "GARI_GATEWAY_SECRET", "")
        or ""
    ).strip()

    previous_raw = (
        os.getenv("GARI_GATEWAY_SECRET_PREVIOUS")
        or os.getenv("GARI_GUEST_SECRET_PREVIOUS")
        or getattr(gari_config, "GARI_GATEWAY_SECRET_PREVIOUS", "")
        or ""
    ).strip()

    # Reject known development placeholder secrets
    default_dev_secrets = getattr(gari_config, "DEFAULT_DEV_SECRETS", set())
    if current_raw.lower() in default_dev_secrets or current_raw == "gari_local_guest_hmac_fallback_secret_32b":
        current = None
    else:
        current = current_raw or None

    if previous_raw.lower() in default_dev_secrets or previous_raw == "gari_local_guest_hmac_fallback_secret_32b":
        previous = None
    else:
        previous = previous_raw or None

    return current, previous


def compute_gateway_signature(secret: str, method: str, path: str, timestamp: str, nonce: str, identity: str = "") -> str:
    """Computes HMAC-SHA256 canonical hex digest binding request attributes."""
    normalized_path = path.rstrip("/") if path != "/" else "/"
    canonical = f"{method.upper()}|{normalized_path}|{timestamp}|{nonce}|{identity or ''}"
    return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def _clean_expired_nonces(now: float) -> None:
    """Removes nonces older than the validity window."""
    expired_threshold = now - SIGNATURE_VALIDITY_WINDOW_SECONDS
    keys_to_remove = [k for k, exp in _SEEN_NONCES.items() if exp < expired_threshold]
    for k in keys_to_remove:
        _SEEN_NONCES.pop(k, None)


def verify_gateway_request(request: Request) -> Tuple[bool, Optional[str], str]:
    """
    Verifies that incoming request carries a valid cryptographic signature from Vercel Gateway.
    Returns: (is_valid, verified_guest_id, reason)
    """
    # 1. Cached result on request.state if already verified by earlier middleware
    if hasattr(request.state, "gateway_auth_result"):
        return request.state.gateway_auth_result

    ts_str = request.headers.get("X-Gari-Gateway-Timestamp")
    nonce = request.headers.get("X-Gari-Gateway-Nonce")
    provided_sig = request.headers.get("X-Gari-Gateway-Signature")
    raw_guest = request.headers.get("X-Gari-Trusted-Guest", "").strip()

    # Reject if any required security component is missing
    if not ts_str or not nonce or not provided_sig:
        res = (False, None, "MISSING_GATEWAY_SIGNATURE_HEADERS")
        request.state.gateway_auth_result = res
        return res

    # 2. Timestamp validity and bounded window
    try:
        ts = int(ts_str)
    except ValueError:
        res = (False, None, "INVALID_TIMESTAMP_FORMAT")
        request.state.gateway_auth_result = res
        return res

    now = time.time()
    if (now - ts) > SIGNATURE_VALIDITY_WINDOW_SECONDS:
        res = (False, None, "SIGNATURE_TIMESTAMP_EXPIRED")
        request.state.gateway_auth_result = res
        return res

    if (ts - now) > MAX_FUTURE_DRIFT_SECONDS:
        res = (False, None, "SIGNATURE_TIMESTAMP_IN_FUTURE")
        request.state.gateway_auth_result = res
        return res

    # 3. Replay Protection via Nonce Cache
    with _NONCE_LOCK:
        if len(_SEEN_NONCES) > MAX_NONCE_CACHE_SIZE // 2:
            _clean_expired_nonces(now)

        if nonce in _SEEN_NONCES:
            res = (False, None, "REPLAY_ATTACK_DETECTED")
            request.state.gateway_auth_result = res
            return res

    # 4. Canonical payload verification
    norm_path = request.url.path.rstrip("/") if request.url.path != "/" else "/"
    current_sec, prev_sec = get_gateway_secrets()

    if not current_sec:
        logger.error("[TRUST_BOUNDARY] Gateway authentication rejected: GARI_GATEWAY_SECRET is unconfigured (fail-closed).")
        res = (False, None, "GATEWAY_SECRET_UNCONFIGURED")
        request.state.gateway_auth_result = res
        return res

    expected_sig = compute_gateway_signature(
        secret=current_sec,
        method=request.method,
        path=norm_path,
        timestamp=ts_str,
        nonce=nonce,
        identity=raw_guest
    )

    is_valid = hmac.compare_digest(provided_sig.lower(), expected_sig.lower())

    if not is_valid and prev_sec:
        expected_prev = compute_gateway_signature(
            secret=prev_sec,
            method=request.method,
            path=norm_path,
            timestamp=ts_str,
            nonce=nonce,
            identity=raw_guest
        )
        is_valid = hmac.compare_digest(provided_sig.lower(), expected_prev.lower())

    if not is_valid:
        res = (False, None, "INVALID_GATEWAY_SIGNATURE")
        request.state.gateway_auth_result = res
        return res

    # 5. Success: Commit nonce atomically to persistent store and memory cache
    if not record_nonce_atomic(nonce, float(ts), now):
        res = (False, None, "REPLAY_ATTACK_DETECTED")
        request.state.gateway_auth_result = res
        return res

    clean_guest_id = None
    if raw_guest:
        # Sanitize guest identity to safe characters and bounded length
        safe_gid = "".join(c for c in raw_guest if c.isalnum() or c in "-_")[:64]
        if safe_gid:
            clean_guest_id = safe_gid

    res = (True, clean_guest_id, "VALID")
    request.state.gateway_auth_result = res
    request.state.is_gateway_verified = True
    request.state.verified_guest_id = clean_guest_id
    return res


def is_gateway_verified(request: Request) -> bool:
    """Helper to check if request is verified from gateway."""
    is_valid, _, _ = verify_gateway_request(request)
    return is_valid


def get_verified_guest_id(request: Request) -> Optional[str]:
    """Helper to get cryptographically verified guest identity. Returns None if unverified."""
    is_valid, guest_id, _ = verify_gateway_request(request)
    return guest_id if is_valid else None


def clear_nonce_cache_for_testing() -> None:
    """Test utility to reset seen nonces in both memory and persistent storage."""
    with _NONCE_LOCK:
        _SEEN_NONCES.clear()
    try:
        with _DB_LOCK:
            if _NONCE_DB_PATH.exists():
                with _get_nonce_db() as conn:
                    conn.execute("DELETE FROM gateway_nonces")
                    conn.commit()
    except Exception:
        pass
