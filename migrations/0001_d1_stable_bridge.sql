-- GARI AgriTech AI Lab — Cloudflare D1 Migration Schema
-- File: migrations/0001_d1_stable_bridge.sql
-- Purpose: ACID Strong-Consistency State Engine for AI Worker Stable Bridge

-- 1. Active Tunnel State Table
CREATE TABLE IF NOT EXISTS tunnel_state (
  id TEXT PRIMARY KEY CHECK (id = 'active'),
  origin TEXT NOT NULL,
  generation INTEGER NOT NULL,
  active_nonce TEXT NOT NULL,
  registered_at TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);

-- 2. Used Nonces Anti-Replay Table
CREATE TABLE IF NOT EXISTS used_nonces (
  nonce TEXT PRIMARY KEY,
  timestamp_ms INTEGER NOT NULL,
  created_at INTEGER NOT NULL
);

-- Index on timestamp_ms for high-performance pruning
CREATE INDEX IF NOT EXISTS idx_nonces_timestamp ON used_nonces(timestamp_ms);

-- 3. Monotonic Generation Trigger
-- Prevents stale generation overwrite at the database engine level.
-- If incoming generation <= existing generation, SQLite aborts and rolls back the entire batch!
CREATE TRIGGER IF NOT EXISTS trg_prevent_stale_generation
BEFORE UPDATE ON tunnel_state
FOR EACH ROW
WHEN NEW.generation <= OLD.generation
BEGIN
  SELECT RAISE(ABORT, 'STALE_GENERATION_DETECTED');
END;

-- 4. Initial Baseline Seed Record
INSERT OR IGNORE INTO tunnel_state (id, origin, generation, active_nonce, registered_at, updated_at)
VALUES ('active', '', 0, '', '1970-01-01T00:00:00.000Z', 0);
