"""Regression tests for transactional quota consumption boundaries."""
import sqlite3
import uuid
from pathlib import Path

import gari_idempotency


def _prepare_db(path: Path, used: int, limit: int):
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("""CREATE TABLE user_quotas (
            client_identifier TEXT PRIMARY KEY, user_id INTEGER, quota_limit INTEGER NOT NULL,
            used_count INTEGER NOT NULL, cycle_start DATETIME NOT NULL,
            cycle_end DATETIME NOT NULL, last_used_at DATETIME, updated_at DATETIME
        )""")
        conn.execute("""INSERT INTO user_quotas
            (client_identifier, user_id, quota_limit, used_count, cycle_start, cycle_end)
            VALUES ('client', 7, ?, ?, CURRENT_TIMESTAMP, datetime('now', '+1 day'))""", (limit, used))
    gari_idempotency.init_idempotency_database(str(path))


def _claim(key: str, path: Path):
    return gari_idempotency.begin_or_get_idempotency(
        idempotency_key=key,
        client_identifier="client",
        user_id=7,
        request_hash=uuid.uuid4().hex,
        db_path=str(path),
    )


def test_metered_plan_consumes_last_turn_and_blocks_next(tmp_path):
    path = tmp_path / "quota.db"
    _prepare_db(path, used=149, limit=150)

    key = "client:last-turn"
    action, _, token = _claim(key, path)
    assert action == "NEW"
    ok, state = gari_idempotency.atomic_deduct_and_complete(
        key, token, "client", 7, True, {"success": True},
        deduct_quota=True, db_path=str(path),
    )
    assert ok is True
    assert state["used_count"] == 150
    assert state["can_classify"] is False

    next_key = "client:over-limit"
    action, _, token = _claim(next_key, path)
    assert action == "NEW"
    ok, state = gari_idempotency.atomic_deduct_and_complete(
        next_key, token, "client", 7, True, {"success": True},
        deduct_quota=True, db_path=str(path),
    )
    assert ok is False
    assert state["quota_exhausted"] is True
    with sqlite3.connect(path) as conn:
        used = conn.execute("SELECT used_count FROM user_quotas WHERE client_identifier='client'").fetchone()[0]
        status = conn.execute("SELECT status FROM idempotency_records WHERE idempotency_key=?", (next_key,)).fetchone()[0]
    assert used == 150
    assert status == "PROCESSING"  # caller can return 429 and mark failed


def test_unlimited_plan_allows_consumption_and_metering(tmp_path):
    path = tmp_path / "unlimited.db"
    _prepare_db(path, used=99, limit=-1)
    key = "client:unlimited"
    action, _, token = _claim(key, path)
    assert action == "NEW"
    ok, state = gari_idempotency.atomic_deduct_and_complete(
        key, token, "client", 7, True, {"success": True},
        deduct_quota=True, db_path=str(path),
    )
    assert ok is True
    assert state["used_count"] == 100
    assert state["can_classify"] is True
